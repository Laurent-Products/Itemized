---
name: basket-check
description: Compare what the user actually pays for their most-bought items against current prices at other stores near them, using their Itemized folder (line_items.csv). Use when the user asks where they could buy their usual items cheaper, whether they're overpaying, or for a basket or price check.
---

# Basket check

Use the user's own purchase history to answer: "for the things I buy most, where is it cheaper?"

## What we learned building Itemized
- Comparing a store's receipt price with that same store's website usually shows no gap.
  Don't spend lookups confirming it.
- The real gaps are between stores (in testing, a regional grocer ran a median ~19% above
  Walmart for the same branded items). Compare across stores.
- Store brands (Trader Joe's, ALDI, Kirkland) have no identical product elsewhere —
  compare against the closest equivalent and say so.

## Steps
1. Find the Itemized folder (see the itemize-receipts skill). Read `line_items.csv` and `receipts.csv`.
2. Pick up to 20 items to check: the most frequently bought branded items with a known size,
   plus the items with the highest total spend. Group rows by brand + product_type + size.
   Use the most recent price paid and where.
3. Get the user's ZIP code from `itemized.json` (`home_zip`); ask once and save it if missing.
4. For each item, search current prices at 2–3 other major stores that serve that ZIP
   (e.g. Walmart, Target, Kroger-family stores, Costco/Sam's for bulk). Match brand and size
   exactly; if sizes differ, compare unit price (per oz, per ct).
5. Write `basket-check-YYYY-MM-DD.csv` in the folder:
   `item, size, paid, paid_at, paid_date, best_price, best_store, unit_price_paid, unit_price_best, gap_pct, source_url, note`
6. Summarize briefly: the biggest savings, the total yearly difference if the user keeps
   buying at their usual pace (from purchase counts), and which store wins most often.

## Honesty rules
- Online prices may differ from a specific local store; say which store page a price came from.
- Note how old each receipt price is; prices drift.
- Never present a sponsored or third-party marketplace listing as the store's own price.
- If an exact match can't be found, say so rather than guessing.
