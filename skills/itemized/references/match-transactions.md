# Match receipts to bank and card charges

Ties each receipt to the charge it produced in the user's bank, card or budgeting app, and lists
the charges that have no receipt. Receipts know *what* was bought; charges prove *that* it was paid.
Matching joins the two.

## 1. Get the charges

Use the first source that works, and say which one you used:

1. **Monarch connector** (Monarch's official MCP server): fetch transactions for the receipt period,
   from 2 days before the earliest receipt to 7 days after the latest.
2. **Another budgeting or bank connector** the user has connected: same date range.
3. **An export file:** ask the user to export transactions as CSV (Rocket Money: Transactions → Export;
   Monarch: Transactions → Export; most banks: Download → CSV) and save it to `imports/` in the folder.
   Never ask for, or use, a bank password or session cookie.

When the charges come from a connector, write them to `imports/charges-YYYY-MM-DD.csv` with the
columns `id, date, merchant, amount, category` (spending as positive amounts) before matching.

## 2. Match

Run the script next to this skill:

```
python3 scripts/match.py --folder <Itemized folder> --transactions <charges csv>
```

It reads column names automatically (Rocket Money, Monarch and most bank exports work as they are),
skips income, refunds and transfers, and writes:

- `matches.csv`: `receipt_id, transaction_id, charge_date, charge_merchant, charge_amount, match_type, confidence, note`
- `unmatched-charges.csv`: charges in the receipt period with no receipt, largest first

How it decides: the same amount (within 2 cents), a charge dated 1 day before to 5 days after the
purchase, and a similar merchant name after removing card noise ("TST*", "SQ *", store numbers).
It also handles:
- **Tips:** a restaurant charge up to 30% above the receipt is matched as `tip_added`.
- **Split charges:** one order paid by 2 or 3 charges from the same merchant (common for Amazon) is matched as `split`.
- **Look-alikes:** when two charges fit equally well, confidence is `check` and the note says so.

If the script can't run (no code execution), do the same matching by hand with the same rules.

## 3. Review with the user

Report in a few lines: how many receipts matched, how many need a look (`check`, `tip_added`), how
many receipts have no charge yet (often still pending), and the total of charges with no receipt, with
the 3 to 5 largest. Charges with no receipt are where spending is invisible; suggest where to find each
receipt (Gmail search for the merchant, the store's app, a photo).

Never rewrite `receipts.csv` to add matches; `matches.csv` holds them, keyed by `receipt_id`.

## 4. Write back (only with permission)

If the Monarch connector has write access, offer once to update matched transactions:
- set the transaction's notes to the item list, e.g. "Milk, bananas, Chobani yogurt, Tide Pods (Itemized)";
- for a receipt that spans categories, offer to split the transaction by category using the line items.

Show the first 3 changes and get a clear yes before writing. Change only `high` confidence matches
unless the user confirms the others. Monarch can't undo AI edits, so never bulk-edit without that yes.
Rocket Money has no official connector; for it, keep the results in the folder.

After matching, refresh the report (`references/report.md`); it adds a matching section.
