# Side by side: plain chat vs. Itemized

Same receipts, two ways. Try it yourself with the made-up receipts in
[`sample-folder/receipts/2026/`](sample-folder/receipts/2026/).

## The test

1. **Plain chat:** in a new Claude (or ChatGPT) chat with no skill, paste the four sample receipts and ask:
   "Track these purchases for me." Then, in a *new* chat a week later, paste one more receipt and ask the same.
2. **Itemized:** with the skill installed, ask: "Itemize these receipts." Then add the next receipt and
   ask again. Optionally: "Match them to my bank export" (use [`sample-bank-export.csv`](sample-bank-export.csv)).

## What to compare

| Check | What to look for | Itemized |
|---|---|---|
| Every item, priced right | A coupon applied once, to the right item; tax not listed as an item | Tide Pods logged at $11.97 after the $2.00 coupon; tax in its own column |
| Weighed items | "2.31 LB @ 0.58/LB" read as weight × price, not as quantity 2 | qty 2.31, unit lb, $0.58/lb |
| Package size vs. quantity | "4/5.3OZ" is one pack of four 5.3 oz cups | qty 1, pack_count 4, size 5.3 oz |
| Brand from store codes | "GV" and "KS" expanded | Great Value, Kirkland |
| Math checked | Items add up to the subtotal, subtotal + tax + tip to the total | Checked on every receipt; mismatches flagged `check` |
| Thin receipts | The Amazon email has no item prices | Logged anyway as `incomplete`, with the one step to complete it |
| Same categories next time | The second chat uses the same category names as the first | Fixed category list and schema, every run |
| Builds over time | The new receipt adds to last week's records, without duplicates | Appended to the same spreadsheets; already-logged receipts skipped |
| Something you keep | A file, not a chat answer | `receipts.csv`, `line_items.csv`, `report.html` in your own folder |
| Price changes | "Your milk went from $3.29 to $3.48" | In the report, with median price change |
| Tied to your bank | Each receipt linked to its charge, and charges with no receipt listed | `matches.csv`, `unmatched-charges.csv` |

The Itemized column is the actual output in [`sample-folder/`](sample-folder/). See the finished
[report](sample-folder/report.html) (download and open in a browser) or the screenshot in the README.
