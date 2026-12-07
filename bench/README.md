# Benchmark: accuracy and tokens per receipt

Compares a plain "extract this receipt" prompt with Itemized's rules and file prep, on made-up
receipts with known answers (`receipts/` and `expected/`).

```
pip install anthropic
ant auth login            # or set ANTHROPIC_API_KEY
python3 bench/run.py                          # default model
python3 bench/run.py --model claude-sonnet-5-5 --effort low
```

It prints per-receipt accuracy (date, totals, item count, every line total) and average input,
cached and output tokens per receipt. A run costs a few cents.

What it measures and what it doesn't: this is the extraction step only. In a real run most token
savings come from the workflow (skipping non-receipt emails before opening them, reading each
receipt once, scripts writing the spreadsheets), which a single-call benchmark can't show.

Add your own receipts to test privately: drop a photo or PDF in `receipts/` with an answer file in
`expected/`, and don't commit them.
