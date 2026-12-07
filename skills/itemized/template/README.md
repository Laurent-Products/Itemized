# Your Itemized folder

This folder is yours. Claude fills it in; you can open everything with any spreadsheet app.

- `receipts/YYYY/` — one file per receipt, named `date_store_total` (e.g. `2026-10-02_dierbergs_47-83.pdf`).
- `receipts/inbox/` — drop photos or PDFs here and ask Claude to itemize them.
- `receipts.csv` — one row per receipt. `receipt_id` matches the file name.
- `line_items.csv` — one row per item, linked by `receipt_id`.
- `corrections.csv` — fixes you've made, so future receipts are read correctly.
- `to-do.md` — anything missing detail, with the one step that would complete it.
- `itemized.json` — settings (where this folder lives, last sync date, your ZIP for price checks).
- `report.html` — "What you actually buy": open it in any browser.
- `matches.csv`, `unmatched-charges.csv` — receipts tied to your bank or card charges, and charges with no receipt yet.
- `imports/` — bank or budgeting exports, and Amazon order history files.
