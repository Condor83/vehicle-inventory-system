# `run_batch_scrape.py`

Batch utility that iterates over a slice of dealers, runs the scraping service for each, and prints a token-usage summary.

## Usage

```bash
python3 backend/scripts/run_batch_scrape.py \
    --limit 50 \
    --offset 0 \
    --skip "11035,12159" \
    --make Toyota \
    --model "Land Cruiser"
```

## Key Options

- `--limit`: number of dealers to process in this batch (defaults to 50).
- `--offset`: zero-based offset into the dealer table (useful for paging).
- `--skip`: comma-separated list of dealer codes to exclude.
- `--make` / `--model`: forwarded to the scraping service; defaults target Land Cruiser inventory.

## Output

- Per-dealer status line showing success/failure, vehicle counts, and Firecrawl tokens consumed.
- At the end, a batch summary listing totals (dealers processed, successes, aggregated tokens).

## Typical Workflow

1. Run the script with a moderate `--limit` (e.g., 50) to estimate Firecrawl cost for a larger job.
2. Review failures; fix dealer templates or credentials as needed.
3. Rerun for the remaining offset range until the entire network has been scraped.

## Example Summary

```
=== Batch Summary ===
Dealers processed: 10
Successful scrapes: 9
Total Firecrawl tokens used: 9,383
```
