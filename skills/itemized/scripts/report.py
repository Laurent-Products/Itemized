#!/usr/bin/env python3
"""Build report.html ("What you actually buy") from an Itemized folder.

Usage: python3 report.py --folder PATH_TO_ITEMIZED_FOLDER

Reads receipts.csv, line_items.csv and, if present, matches.csv and unmatched-charges.csv.
Writes report.html (one self-contained page, opens in any browser) and prints a JSON summary
for the chat reply. Standard library only.
"""
import argparse, csv, html, json, os, re, statistics
from collections import defaultdict
from datetime import date

# The page needs no scripts or outside requests, so block them outright.
CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
SPEND_TYPES = {"spending", "interest", "fee", "escrow", ""}
TIER_LABELS = [("absolute_need", "Needs+"), ("standard_need", "Needs"), ("priority_want", "Wants+"), ("want", "Wants")]


def read(folder, name):
    p = os.path.join(folder, name)
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def num(s):
    try:
        return float(str(s).replace("$", "").replace(",", ""))
    except (TypeError, ValueError):
        return None


def money(v):
    return f"${v:,.2f}"


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def key_for(li):
    name = re.sub(r"[^a-z0-9 ]", "", (li.get("item_name") or li.get("raw_name") or "").lower()).strip()
    return (name, (li.get("brand") or "").lower(), li.get("size_amount") or "", (li.get("size_unit") or "").lower())


def bars(rows, total, fmt=money):
    out = []
    for label, val in rows:
        pct = 0 if not total else max(1, round(100 * val / total))
        out.append(f'<div class="bar"><span class="lbl">{html.escape(label)}</span>'
                   f'<span class="track"><span class="fill" style="width:{pct}%"></span></span>'
                   f'<span class="val">{fmt(val)}</span></div>')
    return "\n".join(out)


def table(head, rows):
    th = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    trs = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True)
    folder = ap.parse_args().folder
    if not os.path.exists(os.path.join(folder, "receipts.csv")):
        raise SystemExit(f"No receipts.csv in {folder}. Point --folder at the Itemized folder.")
    receipts, items = read(folder, "receipts.csv"), read(folder, "line_items.csv")
    matches, unmatched = read(folder, "matches.csv"), read(folder, "unmatched-charges.csv")
    rec = {r["receipt_id"]: r for r in receipts}
    dates = sorted(r["purchase_date"] for r in receipts if r.get("purchase_date"))

    spend_total, other = 0.0, defaultdict(float)
    by_cat, by_tier, by_store = defaultdict(float), defaultdict(float), defaultdict(float)
    by_item = defaultdict(lambda: {"spend": 0.0, "count": 0, "qty": 0.0, "label": ""})
    history = defaultdict(list)
    for li in items:
        lt = num(li.get("line_total"))
        if lt is None:
            continue
        mt = (li.get("money_type") or "").strip()
        r = rec.get(li["receipt_id"], {})
        if mt not in SPEND_TYPES:
            other[mt] += lt
            continue
        spend_total += lt
        by_cat[li.get("category") or "Uncategorized"] += lt
        by_tier[li.get("tier") or ""] += lt
        by_store[r.get("merchant", "?")] += lt
        k = key_for(li)
        b = by_item[k]
        b["spend"] += lt
        b["count"] += 1
        b["qty"] += num(li.get("qty")) or 1
        size = f" {li.get('size_amount')} {li.get('size_unit')}".rstrip() if li.get("size_amount") else ""
        b["label"] = (li.get("item_name") or li.get("raw_name") or "?") + size
        up = num(li.get("unit_price"))
        if up and r.get("purchase_date"):
            history[k].append((r["purchase_date"], up, r.get("merchant", "")))
            if li.get("unit") not in ("each", "", None):
                b["per"] = "/" + li["unit"]

    changes = []
    for k, h in history.items():
        h.sort()
        first, last = h[0], h[-1]
        if len(h) >= 2 and first[0] != last[0] and abs(last[1] - first[1]) >= 0.01:
            pct = 100 * (last[1] - first[1]) / first[1]
            changes.append((by_item[k]["label"] + by_item[k].get("per", ""), first, last, pct))
    changes.sort(key=lambda c: -abs(c[3]))
    median_change = round(statistics.median(c[3] for c in changes), 1) if changes else None

    top_spend = sorted(by_item.values(), key=lambda b: -b["spend"])[:10]
    top_count = sorted((b for b in by_item.values() if b["count"] > 1), key=lambda b: -b["count"])[:10]
    open_items = [r for r in receipts if r.get("status") in ("incomplete", "check")]
    open_total = sum(num(r.get("total")) or 0 for r in open_items)
    receipt_spend_total = sum(num(r.get("total")) or 0 for r in receipts)

    summary = {
        "period": f"{dates[0]} to {dates[-1]}" if dates else None,
        "receipts": len(receipts), "line_items": len(items),
        "spending_on_items": round(spend_total, 2),
        "not_spending": {k: round(v, 2) for k, v in other.items()},
        "needs_vs_wants": {lbl: round(by_tier.get(t, 0), 2) for t, lbl in TIER_LABELS},
        "top_categories": [[c, round(v, 2)] for c, v in sorted(by_cat.items(), key=lambda x: -x[1])[:5]],
        "price_changes": len(changes), "median_price_change_pct": median_change,
        "open_receipts": len(open_items),
    }
    if matches:
        matched_ids = {m["receipt_id"] for m in matches if m.get("transaction_id")}
        summary["receipts_matched_to_charges"] = len(matched_ids)
        summary["charges_without_receipt"] = len(unmatched)

    css = """body{font:15px/1.5 -apple-system,system-ui,Segoe UI,sans-serif;max-width:860px;margin:32px auto;padding:0 20px;color:#1d1d1f;background:#fafaf7}
h1{font-size:28px;margin:0}h2{font-size:18px;margin:32px 0 10px;border-bottom:1px solid #e3e3dc;padding-bottom:6px}
.sub{color:#6b6b66;margin:4px 0 20px}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.tile{background:#fff;border:1px solid #e3e3dc;border-radius:10px;padding:12px 14px}.tile b{display:block;font-size:22px}.tile span{color:#6b6b66;font-size:13px}
.bar{display:grid;grid-template-columns:200px 1fr 90px;gap:10px;align-items:center;margin:4px 0}.lbl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.track{background:#ecece6;border-radius:4px;height:12px}.fill{display:block;height:12px;border-radius:4px;background:#2f6f5e}.val{text-align:right;font-variant-numeric:tabular-nums}
table{border-collapse:collapse;width:100%;background:#fff}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid #ecece6;font-size:14px}th{color:#6b6b66;font-weight:600}
.up{color:#b3261e}.down{color:#2f6f5e}.foot{color:#8a8a84;font-size:12px;margin:40px 0}"""

    tiles = [(money(spend_total), "spent on items"), (str(len(receipts)), "receipts"), (str(len(items)), "line items")]
    if other:
        tiles.append((money(sum(other.values())), "saved, invested or paid down"))
    if median_change is not None:
        tiles.append((f"{median_change:+.1f}%", "your typical price change"))
    if matches:
        tiles.append((f"{summary['receipts_matched_to_charges']}/{len(receipts)}", "receipts matched to charges"))
    parts = [f"<h1>What you actually buy</h1><p class='sub'>{html.escape(summary['period'] or '')} · built by Itemized from your own receipts</p>",
             "<div class='tiles'>" + "".join(f"<div class='tile'><b>{v}</b><span>{l}</span></div>" for v, l in tiles) + "</div>"]
    parts.append("<h2>Needs vs. wants</h2>" + bars([(lbl, by_tier.get(t, 0)) for t, lbl in TIER_LABELS], spend_total))
    parts.append("<h2>Where the money goes</h2>" + bars(sorted(by_cat.items(), key=lambda x: -x[1])[:8], spend_total))
    parts.append("<h2>Top items by spend</h2>" + bars([(b["label"], b["spend"]) for b in top_spend], top_spend[0]["spend"] if top_spend else 0))
    if top_count:
        parts.append("<h2>What you buy most often</h2>" + table(["Item", "Times bought", "Total"], [(b["label"], b["count"], money(b["spend"])) for b in top_count]))
    if changes:
        rows = "".join(
            f"<tr><td>{html.escape(l)}</td><td>{money(f[1])} <small>({html.escape(f[0])}, {html.escape(f[2])})</small></td>"
            f"<td>{money(z[1])} <small>({html.escape(z[0])}, {html.escape(z[2])})</small></td>"
            f"<td class='{'up' if p > 0 else 'down'}'>{p:+.1f}%</td></tr>" for l, f, z, p in changes[:15])
        parts.append("<h2>Your prices over time</h2><table><thead><tr><th>Item</th><th>First paid</th><th>Latest</th><th>Change</th></tr></thead><tbody>" + rows + "</tbody></table>")
    parts.append("<h2>Stores</h2>" + bars(sorted(by_store.items(), key=lambda x: -x[1])[:8], spend_total))
    if matches:
        parts.append(f"<h2>Matched to your bank charges</h2><p>{summary['receipts_matched_to_charges']} of {len(receipts)} receipts are tied to a charge. "
                     f"{plural(len(unmatched), 'charge')} in the same period {'has' if len(unmatched) == 1 else 'have'} no receipt yet; see <code>unmatched-charges.csv</code>.</p>")
        if unmatched:
            parts.append(table(["Date", "Merchant", "Amount"], [(u["date"], u["merchant"], money(num(u["amount"]) or 0)) for u in unmatched[:10]]))
    if open_items:
        parts.append(f"<h2>Still open</h2><p>{plural(len(open_items), 'receipt')} ({money(open_total)}) {'needs' if len(open_items) == 1 else 'need'} one more step. See <code>to-do.md</code>.</p>"
                     + table(["Receipt", "Next step"], [(r["receipt_id"], r.get("next_step", "")) for r in open_items[:10]]))
    parts.append(f"<p class='foot'>Made {date.today()} by Itemized, a free, open-source skill. Item spending excludes tax, tip and fees; receipt totals add to {money(receipt_spend_total)}. Everything stays in this folder.</p>")

    head = ("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
            f"<title>What you actually buy</title><style>{css}</style></head>")
    doc = head + "<body>" + "".join(parts) + "</body></html>"
    with open(os.path.join(folder, "report.html"), "w", encoding="utf-8") as f:
        f.write(doc)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
