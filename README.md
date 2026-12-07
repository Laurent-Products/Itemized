# Itemized

**See what you actually buy — item by item — using the AI assistant you already have.**

Itemized started as a standalone receipt-parsing app. As assistants like Claude gained access
to email, files and the web, the app became unnecessary: the valuable part was never the
servers, it was the know-how for reading receipts well. So that know-how is now free and open.

Itemized is a set of [Agent Skills](https://agentskills.io) for Claude and other assistants that:

1. **Find your receipts** in Gmail (or photos you share), skipping shipping notices, refunds and marketing.
2. **Extract every line item** — price, quantity, brand, package size and category.
3. **File them in a folder you own** — Google Drive or a folder on your computer — with each
   receipt named `date_store_total` and logged in `receipts.csv` and `line_items.csv`.
4. **Check your basket** — compare what you pay for your most-bought items with other stores near you.

No accounts, no servers, no subscriptions. Your data stays wherever you choose to put it.

## Install

**Claude app (web or desktop):**
1. Download [`itemize-receipts.zip`](https://github.com/Laurent-Products/Itemized/raw/main/dist/itemize-receipts.zip)
   (and [`basket-check.zip`](https://github.com/Laurent-Products/Itemized/raw/main/dist/basket-check.zip) if you want price checks).
2. In Claude, turn on Settings → Capabilities → "Code execution and file creation", then go to
   Customize → Skills → + → Upload a skill, and upload each ZIP. Works on every plan, Free included.
3. Connect Gmail (and optionally Google Drive) in Claude's connectors.
4. Ask: **"Itemize my receipts from the last 90 days."**

**Claude Code or Cowork (plugin):**
```
/plugin marketplace add Laurent-Products/itemized
/plugin install itemized@itemized
```

**Other assistants:** the skills use the open Agent Skills format (`SKILL.md`), so any tool that
reads skills can load the folders in `skills/` directly.

Claude will ask where to keep your Itemized folder the first time:
- **Google Drive** if it's connected,
- **a folder on your computer** if you use the Claude desktop app,
- otherwise it builds the folder in the chat and gives it to you as a download.

Then try **"Run a basket check"**, and ask Claude to schedule a weekly sync.

## What's in the folder

```
Itemized/
  receipts/2026/2026-10-02_dierbergs_47-83.pdf
  receipts/inbox/          ← drop receipt photos here
  receipts.csv             ← one row per receipt (receipt_id = file name)
  line_items.csv           ← one row per item, linked by receipt_id
  corrections.csv          ← your fixes; Claude applies them to future receipts
  itemized.json            ← settings
```

## Repository layout

```
skills/
  itemize-receipts/   SKILL.md, references/ (classification + extraction rules), template/
  basket-check/       SKILL.md
examples/sample-folder/  made-up receipts showing what the output looks like
.claude-plugin/          plugin and marketplace manifest for Claude Code / Cowork
dist/                    ready-to-upload skill ZIPs
```

## Contributing

Receipt formats are endless. If a store's receipts come out wrong, open an issue with the
(redacted) receipt text and what you expected, or improve `references/extract.md` directly.

## License

MIT — see `LICENSE`.
