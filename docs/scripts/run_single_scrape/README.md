# `run_single_scrape.py`

One-off CLI harness to trigger a scrape for a single dealer and immediately print the results.

## Usage

```bash
python3 backend/scripts/run_single_scrape.py --dealer-code 11035 \
    [--make Toyota] [--model "Land Cruiser"]
```

## What It Does

1. Loads `backend/.env` so database and Firecrawl credentials are available.
2. Creates a manual `ScrapingLog` entry (job id `manual_<uuid>`).
3. Calls the scraping service for the specified dealer/make/model.
4. Prints scrape status, vehicle counts (found/added/updated/prices), and any error message.

## When to Use

- Verifying URL fixes for a single dealer before a larger batch run.
- Manually spot-checking Firecrawl behaviour or data updates.
- Troubleshooting dealers flagged by automated monitoring.

## Example Output

```
Dealer: TETON TOYOTA (11035)
Status: success
Vehicles found: 11
Vehicles added: 0
Vehicles updated: 11
Prices updated: 0
```
