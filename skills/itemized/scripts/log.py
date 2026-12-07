#!/usr/bin/env python3
"""Check, name, file and append extracted receipts to an Itemized folder.

Claude extracts each receipt once and writes a small JSON batch; this script does the rest,
so Claude never has to re-read or rewrite the spreadsheets.

  python3 log.py --folder F --known           # source_refs already logged + last_synced (for Gmail)
  python3 log.py --folder F --input batch.json

batch.json is a list of receipts:
  {"merchant": "...", "purchase_date": "YYYY-MM-DD", "total": 23.79, "subtotal": 22.28, "tax": 1.51,
   "tip": null, "delivery": null, "fees": null, "order_id": "...", "source": "gmail|photo|upload",
   "source_ref": "<gmail id or file name>", "source_file": "<optional path to the original>",
   "status": "<optional: incomplete>", "next_step": "<optional>",
   "items": [[raw_name, item_name, product_type, brand, category, qty, unit_price, line_total,
              size_amount, size_unit, pack_count, unit, money_type, tier, bucket], ...]}
Items may also be objects with those keys. Prints a short JSON result. Standard library only.
"""
import argparse, csv, json, os, re, shutil, sys
from datetime import date, datetime

RECEIPT_COLS = ["receipt_id", "purchase_date", "merchant", "total", "subtotal", "tax", "tip", "delivery",
                "fees", "order_id", "source", "source_ref", "file", "added_at", "status", "next_step"]
ITEM_FIELDS = ["raw_name", "item_name", "product_type", "brand", "category", "qty", "unit_price", "line_total",
               "size_amount", "size_unit", "pack_count", "unit", "money_type", "tier", "bucket"]
LINE_COLS = ["receipt_id", "line_no"] + ITEM_FIELDS + ["corrected"]
CATEGORIES = {"Groceries", "Dining & Coffee", "Household Essentials", "Home & Furniture", "Home Improvement",
              "Housing", "Bills & Subscriptions", "Transportation", "Travel", "Health & Medical",
              "Personal Care & Fitness", "Clothing & Accessories", "Electronics", "Sports & Outdoors",
              "Baby & Kids", "Pets", "Gifts & Celebrations", "Investments & Savings"}
MONEY_TYPES = {"spending", "investment", "savings", "debt_principal", "interest", "fee", "escrow", "transfer", "mixed", ""}
ALLOWED_EXT = {".pdf", ".html", ".htm", ".txt", ".eml", ".jpg", ".jpeg", ".png", ".heic", ".webp", ".gif"}


def safe_cell(v):
    """Stop spreadsheet apps from running text as a formula (CSV injection)."""
    v = "" if v is None else str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def money(v):
    if v in (None, ""):
        return None
    try:
        return round(float(str(v).replace("$", "").replace(",", "")), 2)
    except ValueError:
        return None


def fmt(v):
    return "" if v is None else f"{v:.2f}"


def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")
    return (s or "unknown")[:40].strip("-")


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def append_csv(path, cols, rows):
    new = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, "") for c in cols])


def load_settings(folder):
    p = os.path.join(folder, "itemized.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"version": 1}


def check_math(rec, items):
    """Return a list of problems; empty means the receipt adds up."""
    issues = []
    total, sub = rec["total"], rec["subtotal"]
    lines = [money(i.get("line_total")) for i in items]
    priced = [x for x in lines if x is not None]
    if total is None:
        return ["no total"]
    if sub is not None and sub > total + 0.01:
        issues.append(f"subtotal {fmt(sub)} is more than total {fmt(total)}")
    if items and len(priced) < len(items):
        issues.append(f"{len(items) - len(priced)} items have no price")
    if priced and sub is not None and abs(sum(priced) - sub) > 0.05:
        issues.append(f"items add to {fmt(sum(priced))}, subtotal is {fmt(sub)}")
    if sub is not None:
        extras = sum(x for x in (rec["tax"], rec["tip"], rec["delivery"], rec["fees"]) if x)
        if abs(sub + extras - total) > 0.02:
            issues.append(f"subtotal + tax/tip/fees = {fmt(sub + extras)}, total is {fmt(total)}")
    if len(items) == 1 and priced and priced[0] > total + 0.01:
        issues.append("the only item costs more than the receipt")
    for i in items:
        q, up, lt = money(i.get("qty")), money(i.get("unit_price")), money(i.get("line_total"))
        if q and up is not None and lt is not None and abs(q * up - lt) > max(0.02, 0.01 * lt):
            issues.append(f"'{i.get('item_name') or i.get('raw_name')}': {q} x {fmt(up)} isn't {fmt(lt)}")
            break
    return issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True)
    ap.add_argument("--input")
    ap.add_argument("--known", action="store_true")
    ap.add_argument("--print-rows", action="store_true", help="also print the new rows (for appending to a Google Sheet)")
    a = ap.parse_args()
    folder = os.path.abspath(a.folder)
    rpath, lpath = os.path.join(folder, "receipts.csv"), os.path.join(folder, "line_items.csv")
    existing = read_csv(rpath)
    settings = load_settings(folder)

    if a.known:
        print(json.dumps({"last_synced": settings.get("last_synced"),
                          "known_source_refs": sorted({r.get("source_ref", "") for r in existing} - {""}),
                          "receipts": len(existing)}))
        return
    if not a.input:
        sys.exit("Give --input batch.json (or --known).")
    with open(a.input, encoding="utf-8") as f:
        batch = json.load(f)
    if isinstance(batch, dict):
        batch = batch.get("receipts", [batch])

    known_refs = {r.get("source_ref") for r in existing if r.get("source_ref")}
    known_keys = {(r.get("purchase_date"), slug(r.get("merchant")), r.get("total")) for r in existing}
    used_ids = {r.get("receipt_id") for r in existing}
    today = date.today().isoformat()
    added, skipped, rec_rows, line_rows = [], [], [], []

    for raw in batch:
        rec = {k: raw.get(k) for k in ("merchant", "purchase_date", "order_id", "source", "source_ref", "status", "next_step")}
        for k in ("total", "subtotal", "tax", "tip", "delivery", "fees"):
            rec[k] = money(raw.get(k))
        try:
            d = datetime.strptime(str(rec["purchase_date"])[:10], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            skipped.append({"source_ref": rec["source_ref"], "why": "purchase_date must be YYYY-MM-DD"})
            continue
        ref = rec["source_ref"]
        key = (d.isoformat(), slug(rec["merchant"]), fmt(rec["total"]))
        if (ref and ref in known_refs) or key in known_keys:
            skipped.append({"source_ref": ref, "why": "already logged"})
            continue

        items = []
        for it in raw.get("items") or []:
            items.append(dict(zip(ITEM_FIELDS, it)) if isinstance(it, list) else {k: it.get(k) for k in ITEM_FIELDS})

        base = f"{d.isoformat()}_{slug(rec['merchant'])}_{fmt(rec['total']).replace('.', '-') or 'na'}"
        rid, n = base, 2
        while rid in used_ids:
            rid, n = f"{base}_{n}", n + 1
        used_ids.add(rid)

        issues = check_math(rec, items)
        warnings = []
        for i in items:
            if i.get("category") and i["category"] not in CATEGORIES:
                warnings.append(f"unknown category '{i['category']}'")
            if (i.get("money_type") or "") not in MONEY_TYPES:
                warnings.append(f"unknown money_type '{i.get('money_type')}'")
        status, next_step = rec.get("status") or "", rec.get("next_step") or ""
        if status != "incomplete":
            if issues:
                status = "check"
                next_step = next_step or ("Open the receipt and confirm: " + issues[0])
            else:
                status, next_step = "complete", ""

        file_rel = ""
        src = raw.get("source_file")
        if src:
            ext = os.path.splitext(src)[1].lower()
            hidden = any(part.startswith(".") and part not in (".", "..") for part in os.path.abspath(src).split(os.sep))
            if os.path.isfile(src) and ext in ALLOWED_EXT and not hidden and os.path.getsize(src) <= 25_000_000:
                dest_dir = os.path.join(folder, "receipts", str(d.year))
                os.makedirs(dest_dir, exist_ok=True)
                dest = os.path.join(dest_dir, rid + (".jpg" if ext == ".jpeg" else ext))
                if os.path.abspath(src) != os.path.abspath(dest):
                    shutil.copy2(src, dest)
                file_rel = os.path.relpath(dest, folder)
            else:
                warnings.append("source_file missing or not a receipt type; not copied")

        rec_rows.append({
            "receipt_id": rid, "purchase_date": d.isoformat(), "merchant": safe_cell(rec["merchant"]),
            "total": fmt(rec["total"]), "subtotal": fmt(rec["subtotal"]), "tax": fmt(rec["tax"]),
            "tip": fmt(rec["tip"]), "delivery": fmt(rec["delivery"]), "fees": fmt(rec["fees"]),
            "order_id": safe_cell(rec["order_id"]), "source": safe_cell(rec["source"]),
            "source_ref": safe_cell(ref), "file": file_rel, "added_at": today,
            "status": status, "next_step": safe_cell(next_step)})
        for n_, i in enumerate(items, 1):
            row = {"receipt_id": rid, "line_no": n_, "corrected": ""}
            for k in ITEM_FIELDS:
                v = i.get(k)
                if k in ("unit_price", "line_total"):
                    row[k] = fmt(money(v))
                else:
                    row[k] = safe_cell(v)
            line_rows.append(row)
        known_refs.add(ref)
        known_keys.add(key)
        out = {"receipt_id": rid, "status": status}
        if issues:
            out["issues"] = issues
        if warnings:
            out["warnings"] = sorted(set(warnings))
        added.append(out)

    if rec_rows:
        append_csv(rpath, RECEIPT_COLS, rec_rows)
        append_csv(lpath, LINE_COLS, line_rows)
        settings["last_synced"] = today
        with open(os.path.join(folder, "itemized.json"), "w", encoding="utf-8") as f:
            json.dump(settings, f)
    result = {"added": added, "skipped": skipped, "line_items_added": len(line_rows)}
    if a.print_rows:
        result["receipt_rows"] = [[r.get(c, "") for c in RECEIPT_COLS] for r in rec_rows]
        result["line_rows"] = [[r.get(c, "") for c in LINE_COLS] for r in line_rows]
    print(json.dumps(result))


if __name__ == "__main__":
    main()
