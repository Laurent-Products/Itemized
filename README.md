# Itemized

**Your bank knows where you shopped. Itemized knows what you bought.**

Itemized is a free, open-source skill that teaches your AI assistant to turn receipts into an
item-by-item record of your spending, saved in a folder you own. No app, no account, no server,
no subscription.

It started as a paid receipt app. As assistants like Claude learned to read email and files, the
app stopped being necessary: the valuable part was the know-how for reading receipts well. That
know-how is now free.

![Sample "What you actually buy" report](docs/sample-report.png)

## What it does

1. **Finds your receipts** in Gmail (or photos and PDFs you share), skipping shipping notices, refunds and promos.
2. **Extracts every line item:** price, quantity, brand, package size, category, and needs vs. wants.
   It checks the math on every receipt and flags anything that doesn't add up.
3. **Files it all in your folder** (Google Drive or your computer): each receipt named `date_store_total`,
   logged in `receipts.csv` and `line_items.csv`. Runs again without duplicates, and learns from your corrections.
4. **Shows you what you actually buy:** a one-page report with your top items, needs vs. wants, and
   **your prices over time** ("yogurt went from $4.99 to $5.49").
5. **Matches receipts to your bank charges:** from Monarch's connector or any bank, card or
   Rocket Money export. You see which charge each receipt belongs to, and which charges have no receipt.
6. **Checks your basket:** compares what you pay for your most-bought items with other stores near you.

See the difference for yourself: [plain chat vs. Itemized](examples/side-by-side.md).

## Accurate first, then light on tokens

- **Reads each receipt once.** Small scripts check the math, name and file each receipt, skip
  duplicates and append to the spreadsheets, so the assistant never re-reads or rewrites them.
- **Opens only real receipts.** Emails are sorted from their subject, sender and preview first;
  anything unclear still gets opened, because a missed purchase costs more than one email.
- **Reads text, not pictures of text.** PDF receipts with a text layer and saved emails are turned into
  clean text (a marketing-heavy order email in the benchmark drops by about 70%). Photos are cropped to the
  receipt, and very long receipts are split into overlapping parts so small print stays legible.
- **Checks itself.** Items must add up to the subtotal, and the subtotal plus tax and tip to the total.
  Anything that doesn't is flagged for a second look instead of logged silently.
- **Measure it yourself:** [`bench/`](bench/) compares accuracy and tokens per receipt against a plain prompt.

Receipt extraction doesn't need the largest model; try a faster one and compare with the benchmark.

## Install

**Claude app (web or desktop), any plan including Free:**
1. Download [`itemized.zip`](https://github.com/Laurent-Products/Itemized/raw/main/dist/itemized.zip).
2. In Claude, turn on Settings → Capabilities → "Code execution and file creation", then go to
   Customize → Skills → + → Upload a skill, and upload the ZIP.
3. Connect Gmail (and optionally Google Drive) in Claude's connectors. For bank matching, optionally
   connect Monarch (`https://api.monarch.com/mcp`) or have a transactions export handy.
4. Ask: **"Itemize my receipts from the last 90 days."**

**Claude Code or Cowork (plugin):**
```
/plugin marketplace add Laurent-Products/itemized
/plugin install itemized@itemized
```

**Other assistants:** Itemized uses the open Agent Skills format (`SKILL.md`), so tools that read
skills can load `skills/itemized/` directly.

The first time, Claude asks where to keep your Itemized folder: Google Drive, a folder on your
computer (desktop app), or a download. Then try:
- "Match my receipts to my bank charges"
- "Show me what I actually buy"
- "Run a basket check"
- "Set up a weekly receipt sync"

## What's in your folder

```
Itemized/
  receipts/2026/2026-10-02_dierbergs_47-83.pdf
  receipts/inbox/          ← drop receipt photos here
  receipts.csv             ← one row per receipt (receipt_id = file name)
  line_items.csv           ← one row per item, linked by receipt_id
  report.html              ← "What you actually buy", opens in any browser
  matches.csv              ← each receipt's bank or card charge
  unmatched-charges.csv    ← charges with no receipt yet
  corrections.csv          ← your fixes; applied to future receipts
  to-do.md                 ← anything missing detail, with the one step to complete it
  imports/                 ← bank exports, Amazon order history
  itemized.json            ← settings
```

A complete made-up example lives in [`examples/sample-folder/`](examples/sample-folder/).

## Repository layout

```
skills/itemized/
  SKILL.md                 the main instructions
  references/              receipt classification and extraction rules, charge matching, report, basket check
  scripts/                 log.py, prep.py, match.py, report.py
  template/                empty folder layout
examples/                  sample folder, sample bank export, side-by-side comparison
bench/                     accuracy and token benchmark
.claude-plugin/            plugin and marketplace manifest for Claude Code / Cowork
dist/itemized.zip          ready-to-upload skill
```

## Privacy

Your receipts and spreadsheets stay wherever you put them. Itemized has no server and collects nothing.
Your assistant reads your email and files only through the connectors you choose to turn on.

## Contributing

Receipt formats are endless. If a store's receipts come out wrong, open an issue with the
(redacted) receipt text and what you expected, or improve `skills/itemized/references/extract.md`.
Store-specific tips (Costco, ALDI, Walmart, Target, Kroger...) are especially welcome.

## License

MIT — see `LICENSE`.
