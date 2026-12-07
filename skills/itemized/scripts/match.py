#!/usr/bin/env python3
"""Match Itemized receipts to bank, card or budgeting-app charges.

Usage: python3 match.py --folder PATH_TO_ITEMIZED_FOLDER --transactions CHARGES.csv

CHARGES.csv can be a Rocket Money, Monarch, bank or card export, or a CSV written from a
connector. Column names are detected automatically (date, amount, merchant/name/description,
optional id). Writes matches.csv and unmatched-charges.csv into the folder and prints a JSON
summary. Never edits receipts.csv. Standard library only.
"""
import argparse, csv, difflib, itertools, json, os, re, sys
from datetime import datetime

DATE_COLS = ["date", "transaction date", "posted date", "post date", "original date"]
AMOUNT_COLS = ["amount", "debit", "transaction amount"]
NAME_COLS = ["merchant", "custom name", "name", "description", "original statement", "payee", "original description"]
ID_COLS = ["id", "transaction id", "transaction_id"]
CATEGORY_COLS = ["category"]
SKIP_WORDS = ["transfer", "credit card payment", "income", "paycheck", "payroll", "interest earned", "refund"]
DATE_WINDOW = (-1, 5)  # charge may post 1 day before to 5 days after the purchase


def parse_date(s):
    s = (s or "").strip()
    for cand in (s, s[:10], s.split(" ")[0]):
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%d %b %Y", "%b %d, %Y"):
            try:
                return datetime.strptime(cand, fmt).date()
            except ValueError:
                continue
    return None


def parse_amount(s):
    s = (s or "").strip().replace("$", "").replace(",", "")
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def pick(header, options):
    low = {h.lower().strip(): h for h in header}
    for o in options:
        if o in low:
            return low[o]
    return None


NOISE = re.compile(r"^(tst\*|sq \*|sq\*|pos |pp\*|paypal \*|dd \*|sp \*|ach |debit card purchase )", re.I)


def norm(name):
    n = NOISE.sub("", (name or "").lower().strip())
    n = re.sub(r"[#*].*$", "", n)          # store numbers, reference codes
    n = re.sub(r"\d+", " ", n)
    n = re.sub(r"[^a-z& ]", " ", n)
    n = re.sub(r"\b(the|inc|llc|co|store|stores|market|com|www)\b", " ", n)
    return " ".join(n.split())


def name_sim(a, b):
    a, b = norm(a), norm(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 1.0
    ta, tb = set(a.split()), set(b.split())
    overlap = len(ta & tb) / max(1, min(len(ta), len(tb)))
    return max(overlap, difflib.SequenceMatcher(None, a, b).ratio())


def load_charges(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return []
    h = rows[0].keys()
    dc, ac, nc = pick(h, DATE_COLS), pick(h, AMOUNT_COLS), pick(h, NAME_COLS)
    ic, cc = pick(h, ID_COLS), pick(h, CATEGORY_COLS)
    if not (dc and ac and nc):
        sys.exit(f"Could not find date/amount/merchant columns in {path}. Columns: {list(h)}")
    amounts = [parse_amount(r.get(ac)) for r in rows]
    negatives = sum(1 for a in amounts if a is not None and a < 0)
    expenses_negative = negatives > len(rows) / 2   # Monarch and most banks: spending is negative
    out = []
    for i, r in enumerate(rows):
        a, d = parse_amount(r.get(ac)), parse_date(r.get(dc))
        if a is None or d is None:
            continue
        spend = -a if expenses_negative else a
        if spend <= 0:
            continue  # income, refunds, credits
        cat = (r.get(cc) or "") if cc else ""
        name = r.get(nc) or ""
        if any(w in (cat + " " + name).lower() for w in SKIP_WORDS):
            continue
        out.append({"id": (r.get(ic) or "").strip() if ic else f"row-{i + 2}", "date": d,
                    "merchant": name.strip(), "amount": round(spend, 2), "category": cat})
    return out


def safe_cell(v):
    """Stop spreadsheet apps from running text as a formula (CSV injection)."""
    v = "" if v is None else str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def load_receipts(folder):
    if not os.path.exists(os.path.join(folder, "receipts.csv")):
        sys.exit(f"No receipts.csv in {folder}. Point --folder at the Itemized folder.")
    with open(os.path.join(folder, "receipts.csv"), newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        t, d = parse_amount(r.get("total")), parse_date(r.get("purchase_date"))
        if t is None or d is None:
            continue
        out.append({"receipt_id": r["receipt_id"], "date": d, "merchant": r.get("merchant", ""),
                    "total": round(t, 2), "tip": parse_amount(r.get("tip")) or 0.0})
    return out


def score(rec, ch):
    days = (ch["date"] - rec["date"]).days
    if not (DATE_WINDOW[0] <= days <= DATE_WINDOW[1]):
        return None
    sim = name_sim(rec["merchant"], ch["merchant"])
    diff = round(ch["amount"] - rec["total"], 2)
    if abs(diff) <= 0.02:
        kind, amt_score = "exact", 1.0
    elif 0 < diff <= rec["total"] * 0.30 and sim >= 0.6:
        # restaurant charge includes a tip added (or changed) after the receipt was printed
        kind, amt_score = "tip_added", 0.6
    else:
        return None
    if sim < 0.35 and kind != "exact":
        return None
    s = amt_score * 2 + sim + (1 - abs(days) / 6) * 0.5
    return {"kind": kind, "score": round(s, 3), "sim": round(sim, 2), "days": days, "diff": diff}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True)
    ap.add_argument("--transactions", required=True)
    args = ap.parse_args()
    receipts, charges = load_receipts(args.folder), load_charges(args.transactions)

    cands = []
    for r in receipts:
        for c in charges:
            s = score(r, c)
            if s:
                cands.append((s["score"], r["receipt_id"], c["id"], s))
    cands.sort(key=lambda x: -x[0])

    by_receipt = {}
    for sc, rid, cid, s in cands:
        by_receipt.setdefault(rid, []).append((sc, cid, s))

    used_c, matches = set(), {}
    for sc, rid, cid, s in cands:
        if rid in matches or cid in used_c:
            continue
        others = [x for x in by_receipt[rid] if x[1] != cid and x[1] not in used_c]
        ambiguous = bool(others and others[0][0] >= sc - 0.15)
        if s["kind"] == "exact" and s["sim"] >= 0.5 and not ambiguous:
            conf = "high"
        elif ambiguous:
            conf = "check"
        else:
            conf = "medium"
        matches[rid] = (cid, s, conf, ambiguous)
        used_c.add(cid)

    # Split charges: one receipt paid by 2-3 charges from the same merchant (common for Amazon)
    ch_by_id = {c["id"]: c for c in charges}
    split = {}
    for r in receipts:
        if r["receipt_id"] in matches:
            continue
        pool = [c for c in charges if c["id"] not in used_c and name_sim(r["merchant"], c["merchant"]) >= 0.6
                and -1 <= (c["date"] - r["date"]).days <= 14]
        found = None
        for k in (2, 3):
            for combo in itertools.combinations(pool[:12], k):
                if abs(sum(c["amount"] for c in combo) - r["total"]) <= 0.02:
                    found = combo
                    break
            if found:
                break
        if found:
            split[r["receipt_id"]] = found
            used_c.update(c["id"] for c in found)

    with open(os.path.join(args.folder, "matches.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["receipt_id", "transaction_id", "charge_date", "charge_merchant", "charge_amount",
                    "match_type", "confidence", "note"])
        for rid, (cid, s, conf, amb) in matches.items():
            c = ch_by_id[cid]
            note = ""
            if s["kind"] == "tip_added":
                note = f"charge is ${s['diff']:.2f} more than the receipt; likely a tip added or changed after printing"
            if amb:
                note = (note + "; " if note else "") + "another charge also fits; confirm"
            w.writerow([safe_cell(rid), safe_cell(cid), c["date"], safe_cell(c["merchant"]), f"{c['amount']:.2f}", s["kind"], conf, note])
        for rid, combo in split.items():
            for c in combo:
                w.writerow([safe_cell(rid), safe_cell(c["id"]), c["date"], safe_cell(c["merchant"]), f"{c['amount']:.2f}", "split", "medium",
                            f"one of {len(combo)} charges that add up to the receipt total"])
        for r in receipts:
            if r["receipt_id"] not in matches and r["receipt_id"] not in split:
                w.writerow([safe_cell(r["receipt_id"]), "", "", "", "", "none", "", "no matching charge found"])

    unmatched = []
    if receipts:
        lo = min(r["date"] for r in receipts)
        hi = max(r["date"] for r in receipts)
        unmatched = [c for c in charges if c["id"] not in used_c and lo <= c["date"] <= hi]
    with open(os.path.join(args.folder, "unmatched-charges.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["transaction_id", "date", "merchant", "amount", "category"])
        for c in sorted(unmatched, key=lambda c: -c["amount"]):
            w.writerow([safe_cell(c["id"]), c["date"], safe_cell(c["merchant"]), f"{c['amount']:.2f}", safe_cell(c["category"])])

    conf_counts = {}
    for _, (_, _, conf, _) in matches.items():
        conf_counts[conf] = conf_counts.get(conf, 0) + 1
    print(json.dumps({
        "receipts": len(receipts), "charges_read": len(charges),
        "matched": len(matches) + len(split), "by_confidence": conf_counts, "split_matches": len(split),
        "receipts_without_charge": len(receipts) - len(matches) - len(split),
        "charges_without_receipt": len(unmatched),
        "charges_without_receipt_total": round(sum(c["amount"] for c in unmatched), 2),
    }, indent=2, default=str))


if __name__ == "__main__":
    main()
