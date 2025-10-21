# Scraping Service (`backend/app/services/scraping.py`)

The scraping service orchestrates Firecrawl-powered inventory collection and database upserts. It is the primary entry point used by API routes, CLI helpers, and batch jobs to collect Land Cruiser (or other model) inventory across all configured dealers.

## Responsibilities

- Resolve the correct inventory URL for a dealer using stored templates, backend heuristics, SmartPath fallbacks, and geo-specific DealerSocket patterns.
- Call Firecrawl's `/extract` API to pull vehicle cards, enriching them with VIN, pricing, colour, and powertrain data when available.
- When the list view lacks VINs (or other required attributes), automatically re-scrape each vehicle detail URL to backfill the missing information.
- Normalise and upsert vehicle details into the `vehicles`, `dealer_inventory`, and `price_history` tables, tracking price deltas and metadata history.
- Record token consumption and the final `target_url` on each `ScrapingLog` row so usage and URLs can be audited later.

## Key Behaviours

- **URL candidate generation**: `_candidate_inventory_urls` prioritises dealer-specific templates, backend-generated URLs, SmartPath domains, and common fallbacks. Dealer-specific overrides can be written via `inventory_url_template` in the database.
- **Detail-page fallback**: `_backfill_missing_details` re-uses Firecrawl to click into individual vehicle pages when VINs or colours are missing from the search results. The detail scrape uses the same schema and merges the new data transparently.
- **Token tracking**: Both list and detail scrapes return the Firecrawl `tokensUsed` metadata. Batch tooling summarises this to estimate scraping cost across the dealer network.
- **Safe string lengths**: The service truncates long strings (e.g., drivetrain descriptions) to the SQL column limits before updating SQLAlchemy models, avoiding `StringDataRightTruncation` errors.

## Extending the Service

- Add new backend heuristics or dealer-specific templates in `url_patterns.py`, then ensure `_candidate_inventory_urls` includes them in the candidate list.
- Introduce extra fields by expanding the list and detail schemas; the upsert helper `_update_vehicle_from_data` handles normalisation and truncation.
- Integrate new Firecrawl actions (wait, click, scroll) by updating the `scrape_options` when calling `.extract`.

## Related Utilities

- [`firecrawl_client`](../firecrawl_client/README.md) – async helper that wraps Firecrawl REST calls with retry/polling logic.
- [`url_patterns`](../url_patterns/README.md) – shared URL templates keyed by detected dealer backend types.
