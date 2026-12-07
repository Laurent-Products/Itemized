# The "What you actually buy" report

A one-page summary the user can open in any browser, saved as `report.html` in the Itemized folder.
It's the payoff of the whole skill: build it at the end of every itemize run, and whenever the user
asks about their spending, what they buy, or price changes.

## Build it

```
python3 scripts/report.py --folder <Itemized folder>
```

It reads `receipts.csv`, `line_items.csv` and, when present, `matches.csv` and
`unmatched-charges.csv`, writes `report.html`, and prints a JSON summary. The page shows:

- totals: spent on items, receipts, line items, money saved, invested or paid down;
- needs vs. wants, top categories, top items by spend, what the user buys most often;
- **your prices over time:** every item bought more than once at a different price, first vs. latest,
  and the user's typical (median) price change, their personal inflation;
- stores, matched charges and charges with no receipt (after matching), and anything still open.

Google Drive storage: build the page in the chat workspace and save `report.html` to the Drive
folder. No code execution: write a short version of the same sections in the chat instead.

## Tell the user

Lead with one or two things they couldn't see before, in plain words, for example:
"Your groceries ran about 7% higher than a month ago; yogurt went up the most, from $4.99 to $5.49."
or "Dining was 41% of your item spending." Then point to `report.html`. Don't list every number.

Only call out a price change when the item, brand and size match. Say how many receipts it's based
on when there are fewer than 20, so nobody reads too much into a small sample.
