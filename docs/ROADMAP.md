# Roadmap & Upcoming Work

The next development cycle focuses on tightening the scraping pipeline and reducing Firecrawl extract consumption.

## 1. Repository Cleanup
- Remove legacy classification and exploratory scripts from `backend/scripts/`.
- Keep only the operational utilities (`run_single_scrape.py`, `run_batch_scrape.py`, `update_dealer_urls.py`, `scrape_vdp_markdown.py`, `seed_database.py`).

## 2. HTML Parsing Modules
- ✅ Create `app/services/html_parsers.py` scaffolding with backend-specific inventory parsers and a VDP parser helper.
- ✅ Integrate the scraping service to attempt HTML parsing (both list pages and VDPs) before triggering Firecrawl extract.
- ✅ Expand each parser with robust selectors per backend and add fixtures/tests (`tests/services/test_html_parsers.py`).

## 3. Full Fleet Scrape & Metrics
- ☐ Re-run `run_batch_scrape.py` across the remaining dealers once the parsers are in place.
- ☐ Capture Firecrawl `tokens_used` per dealer and summarise totals for future budgeting.
- ☐ Log any dealers that still require extract fallback for further tuning.
  - _Note_: manual validation scrapes are pending because the local Postgres/Redis stack is not available inside the current workspace. Bring the services up (or point to a remote instance) before running the CLI validators (`run_single_scrape.py`, `run_batch_scrape.py`).

## 4. Token Optimisation
- Cache list- and detail-page scrapes via `maxAge` to avoid redundant calls.
- Short-circuit VDP visits when list pages supply VIN + price.
- Update status fields (sold/in-transit/in-production) when VDP evidence shows vehicles are no longer available.
