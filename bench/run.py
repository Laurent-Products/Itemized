#!/usr/bin/env python3
"""Itemized benchmark: accuracy and tokens per receipt, plain prompt vs. Itemized.

  pip install anthropic
  ant auth login            # or set ANTHROPIC_API_KEY
  python3 bench/run.py [--model claude-opus-5-5] [--effort low]

Each receipt in bench/receipts/ (made-up .txt/.html, or your own .jpg/.png/.pdf you keep
private) is extracted twice:
  plain    - a short "extract this receipt as JSON" prompt, the original file as-is
  itemized - Itemized's extraction rules (cached) and the file after scripts/prep.py
and scored against bench/expected/<name>.json. Costs a few cents per run.
"""
import argparse, base64, json, os, re, subprocess, sys, tempfile  # nosec B404

import anthropic

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "itemized")
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}

PLAIN = ("Extract this receipt as JSON with keys merchant, purchase_date (YYYY-MM-DD), total, subtotal, "
         "tax, tip, items (list of objects with name, qty, unit_price, line_total). Reply with JSON only.")
ITEMIZED_OUT = """Output one JSON object only, no prose:
{"merchant":..., "purchase_date":"YYYY-MM-DD", "total":n, "subtotal":n|null, "tax":n|null, "tip":n|null,
 "items":[[raw_name, item_name, product_type, brand, category, qty, unit_price, line_total, size_amount,
           size_unit, pack_count, unit, money_type, tier, bucket], ...]}
Use null for anything not printed. "total" is what was actually charged. Before answering, check that
line totals add up to the subtotal and subtotal + tax + tip to the total; if not, look again."""


def content_for(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        mt = "image/jpeg" if ext in (".jpg", ".jpeg") else f"image/{ext[1:]}"
        return {"type": "image", "source": {"type": "base64", "media_type": mt,
                                             "data": base64.standard_b64encode(open(path, "rb").read()).decode()}}
    if ext == ".pdf":
        return {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                                "data": base64.standard_b64encode(open(path, "rb").read()).decode()}}
    return {"type": "text", "text": open(path, encoding="utf-8", errors="replace").read()}


def prep(path, out):
    r = subprocess.run([sys.executable, "-I", os.path.join(SKILL, "scripts", "prep.py"), "--out", out, path],  # nosec B603
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)[0]["read"]


def ask(client, args, system, blocks, prompt):
    kw = dict(model=args.model, max_tokens=8000,
              messages=[{"role": "user", "content": blocks + [{"type": "text", "text": prompt}]}])
    if system:
        kw["system"] = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
    if args.effort:
        kw["output_config"] = {"effort": args.effort}
    resp = client.messages.create(**kw)
    if resp.stop_reason == "refusal":
        return None, resp.usage
    text = "".join(b.text for b in resp.content if b.type == "text")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return (json.loads(m.group(0)) if m else None), resp.usage
    except ValueError:
        return None, resp.usage


def num(v):
    try:
        return round(float(str(v).replace("$", "").replace(",", "")), 2)
    except (TypeError, ValueError):
        return None


def score(out, exp, arm):
    """Share of checks passed: date, total, subtotal, tax, tip, item count, each line total."""
    if not out:
        return 0.0, ["no parsable answer"]
    if arm == "itemized":
        lines = [num(i[7]) if isinstance(i, list) and len(i) > 7 else num((i or {}).get("line_total"))
                 for i in out.get("items") or []]
    else:
        lines = [num((i or {}).get("line_total")) for i in out.get("items") or []]
    checks, misses = 0, []

    def check(name, ok):
        nonlocal checks
        if ok:
            checks += 1
        else:
            misses.append(name)

    check("date", str(out.get("purchase_date", ""))[:10] == exp["purchase_date"])
    for k in ("total", "subtotal", "tax", "tip"):
        check(k, num(out.get(k)) == exp[k] or (exp[k] is None and num(out.get(k)) in (None, 0.0)))
    check("item count", len(lines) == len(exp["line_totals"]))
    pool = list(lines)
    for lt in exp["line_totals"]:
        if lt in pool:
            pool.remove(lt)
            check("line", True)
        else:
            check(f"line {lt}", False)
    total_checks = 6 + len(exp["line_totals"])
    return checks / total_checks, misses


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--effort", default=None, help="low | medium | high (optional)")
    args = ap.parse_args()
    client = anthropic.Anthropic()
    rules = open(os.path.join(SKILL, "references", "extract.md"), encoding="utf-8").read()
    system = "You extract purchase receipts for Itemized.\n\n" + rules
    rdir, edir = os.path.join(ROOT, "bench", "receipts"), os.path.join(ROOT, "bench", "expected")
    tmp = tempfile.mkdtemp()
    totals = {a: {"score": 0.0, "in": 0, "cache_read": 0, "cache_write": 0, "out": 0} for a in ("plain", "itemized")}
    rows = []
    files = sorted(f for f in os.listdir(rdir) if not f.startswith("."))
    for f in files:
        exp_path = os.path.join(edir, os.path.splitext(f)[0] + ".json")
        if not os.path.exists(exp_path):
            continue
        exp = json.load(open(exp_path))
        path = os.path.join(rdir, f)
        res = {}
        for arm in ("plain", "itemized"):
            if arm == "plain":
                out, u = ask(client, args, None, [content_for(path)], PLAIN)
            else:
                out, u = ask(client, args, system, [content_for(p) for p in prep(path, tmp)], ITEMIZED_OUT)
            s, misses = score(out, exp, arm)
            t = totals[arm]
            t["score"] += s
            t["in"] += u.input_tokens
            t["cache_read"] += getattr(u, "cache_read_input_tokens", 0) or 0
            t["cache_write"] += getattr(u, "cache_creation_input_tokens", 0) or 0
            t["out"] += u.output_tokens
            res[arm] = (s, misses)
        rows.append((f, res))
        print(f"{f:42s} plain {res['plain'][0]:5.0%}  itemized {res['itemized'][0]:5.0%}"
              f"   misses: plain {res['plain'][1] or '-'} | itemized {res['itemized'][1] or '-'}")
    n = len(rows)
    pin, pout = PRICES.get(args.model, (None, None))
    print(f"\n{n} receipts, model {args.model}" + (f", effort {args.effort}" if args.effort else ""))
    for arm, t in totals.items():
        cost = ""
        if pin:
            dollars = (t["in"] * pin + t["cache_write"] * pin * 1.25 + t["cache_read"] * pin * 0.1 + t["out"] * pout) / 1e6
            cost = f"  ~${dollars / n:.4f}/receipt"
        print(f"{arm:9s} accuracy {t['score'] / n:6.1%}  input {t['in'] / n:7.0f}  cached-in "
              f"{(t['cache_read'] + t['cache_write']) / n:6.0f}  output {t['out'] / n:6.0f} tokens/receipt{cost}")


if __name__ == "__main__":
    main()
