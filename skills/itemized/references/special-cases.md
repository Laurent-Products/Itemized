# Special cases

Read the section you need when you meet one of these.

## Amazon

Order-confirmation emails list only item categories ("1 item: Household Supplies") and each
order's Grand Total, with no item names or prices. One email can cover several orders: log one
receipt per order number, each category as a line with no price, `status` `incomplete`, and
`next_step`: "Amazon doesn't email item details. Request your order history (Amazon → Account →
Request your data → Your Orders), then save the file Amazon sends into this folder."

On every run, complete these when you can:
- **Order history file:** look in the folder, `imports/` and `receipts/inbox/` for an Amazon export
  (a zip, or `Retail.OrderHistory*.csv` / `*Order*History*.csv`). Match rows to Amazon receipts by
  order number, replace the category lines with the real items (name, qty, unit price, tax where
  given), check they add up to the order total, then set `complete` and clear `next_step`. Move the
  export into `imports/` so it isn't processed twice. (Updating those rows is the one time you
  rewrite rows: change only the matched receipts.)
- **"Your data is ready" email from Amazon:** tell the user to download it and save it to the folder.
  Never open Amazon or sign in for the user.

## Mortgage and loan payments

A "payment received" notice with no breakdown is `money_type` `mixed`, `incomplete`, with
`next_step`: "Send one statement, or the principal / interest / escrow split, and future payments
from this lender will be split automatically." Once known, split it into `debt_principal`,
`interest` and `escrow` lines and save the pattern in `corrections.csv` (field `split`).

## Bank or card alerts

An alert with only an amount proves a purchase: log merchant, date and total as `incomplete`, with
`next_step`: "Forward the receipt or snap a photo into receipts/inbox."

## Blurry or cut-off photos

Log what is legible, mark it `check`, and say exactly what to retake ("Retake the photo of the bottom half").

## Google Drive storage

Create a folder `Itemized` with receipt files in `Itemized/receipts/YYYY/` and a Google Sheet
`Itemized log` with tabs `receipts`, `line_items` and `corrections` (same columns as the CSVs).
Keep a working copy of the CSVs in the chat workspace, run the scripts there with `--print-rows`,
and append only the new rows they print to the Sheet, as raw values (never as formulas).

## to-do.md example

```
# Itemized to-do  (updated 2026-11-13)
- [ ] 2 Amazon orders missing item details ($64.20) — request your Amazon order history: Account → Request your data → Your Orders
- [ ] Mortgage payment, Nov 2 ($1,450.00) — send one statement or the principal / interest / escrow split
```
