# Extracting a receipt

Adapted from Itemized's production parser (text and image paths).

## Fields

Receipt: `merchant`, `purchase_date` (YYYY-MM-DD), `total`, `subtotal`, `tax`, `tip`,
`delivery`, `order_id`, `is_recurring`.

Each line item: `raw_name` (exactly as printed), `item_name` (clean display name),
`product_type` (specific type for grouping, e.g. "Ground Beef", "Water Filters" — never
"Other" or "Electronics"), `brand`, `category`, `qty`, `unit_price`, `line_total`,
`size_amount`, `size_unit`, `pack_count`, `unit` (each, lb, ...), `money_type`, `tier`, `bucket`.

## Prices
- `unit_price` is the pre-tax price of one unit; `line_total` is qty x unit price.
- `subtotal` = items before tax; `total` = what was actually charged (look for "Order Total",
  "Amount Due", "Amount Paid", "Balance Due", "You Paid").
- Tax: "Tax", "Sales Tax", "Estimated Tax", "Tax Collected". Always capture it when shown.
- Never give an item the order total as its price on a multi-item order. If every item has
  the same price, you are probably reading the total — look again.
- If an item's price is missing: one-item order → subtotal (or total minus tax);
  otherwise leave the price blank and mark the receipt `incomplete`.
- Never leave a price at 0 when the receipt has a total.

## Purchase date
The date the purchase was made, as printed in the receipt or email body ("Order Date",
"Order Placed", "Transaction Date"). Not the email's sent date when they differ. Never today's date.

## Every item
- Extract every purchased item. Grocery receipts often have 20-50+ lines; include PLU and
  department-code items and weighed items (price per lb/kg).
- "and 4 more items" in a subject means keep looking until you have them all.
- Not line items: tax, shipping, discounts, coupons, "Continue shopping", recommendations.
  Put a delivery or shipping fee in `delivery`, not as an item.
- Promo lines such as "2 FOR $5.00" or "1 @ 2 FOR $5.00": record the price actually paid
  per unit and keep the promo text in `raw_name`.

## Package size vs quantity
`qty` is how many packages were bought. `size_amount` + `size_unit` describe ONE unit inside
the package; `pack_count` is how many units are in one package (default 1).
- "Sargento Sliced Cheese 12 ct" → size 12 ct, pack_count 1
- "Aquafina Water 24 PK 16.9 FL OZ" → pack_count 24, size 16.9 fl oz
- "Chobani Yogurt 4/5.3OZ" → pack_count 4, size 5.3 oz
- "Tropicana OJ 64 fl oz" → size 64 fl oz, pack_count 1
Leave a field blank when it isn't stated. Never invent a pack breakdown.

## Brand
Take the brand from the item name: "KS ORG EGGS" → Kirkland, "GV WHOLE MILK" → Great Value,
"Tide Pods" → Tide. Store brands (Kirkland, Great Value, Good & Gather, 365, Member's Mark,
Trader Joe's) are valid brands. The retailer itself is never the brand. Leave blank if unclear.

## Clean names
`item_name` is human-readable: drop quantity prefixes ("60pcs", "3 Pack"), size codes,
truncation ("...") and SKU numbers. Expand obvious abbreviations ("SFT PHILI CA CHS" →
"Philadelphia Soft Cream Cheese").

## Categories (pick exactly one, never "Other")
Groceries · Dining & Coffee · Household Essentials · Home & Furniture · Home Improvement ·
Housing · Bills & Subscriptions · Transportation · Travel · Health & Medical · Personal Care & Fitness ·
Clothing & Accessories · Electronics · Sports & Outdoors · Baby & Kids · Pets · Gifts & Celebrations ·
Investments & Savings

`Housing` = mortgage, rent, HOA, property tax, home insurance. Utilities stay in Bills & Subscriptions.

## What the money did (`money_type`)
Not every dollar out is spending. Tag each line with one of:
- `spending` — consumed: goods, services, meals, subscriptions, gifts.
- `investment` — bought an asset: stocks, ETFs, crypto, recurring buys (Robinhood, Vanguard, Coinbase).
- `savings` — moved into a savings, HSA, 529 or similar account you still own.
- `debt_principal` — paid down a balance you owe (mortgage or loan principal). Builds equity; not spending.
- `interest` — the cost of borrowing (mortgage, loan or card interest). Spending with nothing left over.
- `fee` — service, late, overdraft, processing or platform fees.
- `escrow` — property tax and home insurance collected with a mortgage payment.
- `transfer` — money moved between your own accounts. Usually skip these entirely.
- `mixed` — one payment that combines several of the above but the email doesn't say how
  (e.g. a mortgage "payment received" notice). Log it whole, mark the receipt `incomplete`, and ask the
  user for one statement or the split.

**Split payments into lines when the breakdown is known.** For example, a $1,500.00 mortgage payment with a
statement showing $500.00 principal, $700.00 interest and $300.00 escrow becomes three lines:
`debt_principal`, `interest`, `escrow`. Save the split pattern in `corrections.csv` (field `split`)
so the next month's payment from the same lender is split the same way, adjusting principal vs
interest from the new statement when one is available.

`bucket` (for investment, savings and debt_principal lines): `retirement`, `hsa`,
`investment_taxable`, `investment_crypto`, `savings`, `home_equity`, `debt_payoff`, `other`.

## Needs vs wants (`tier`, for spending, interest, fee and escrow lines)
- `absolute_need` (Needs+) — missing it means instability: housing, utilities, insurance, core groceries.
- `standard_need` (Needs) — expected obligations: car payment, phone, internet, gas, household supplies.
- `priority_want` (Wants+) — chosen and protected: kids' activities, date nights, gym.
- `want` (Wants) — nice to have, cut first: dining out, impulse buys, most subscriptions.
Start from these defaults by category; the user's corrections (field `tier`) always win.
Leave `tier` blank for investment, savings and debt_principal lines.

## Recurring
`is_recurring` is true for subscription renewals, auto-pay, and scheduled or recurring investments.
