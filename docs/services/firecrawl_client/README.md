# Firecrawl Client (`backend/app/services/firecrawl_client.py`)

This lightweight async wrapper standardises how the codebase talks to the Firecrawl v2 API.

## Responsibilities

- Inject the configured API key and default timeout into Firecrawl requests.
- Expose `scrape(url, **options)` for single-page markdown/HTML retrieval.
- Expose `extract(urls, prompt, schema, scrape_options)` to run the LLM-powered extractor and poll until completion.
- Return Firecrawl metadata (including `tokensUsed` and job status) alongside the extracted JSON so callers can report usage.

## Behaviour Notes

- Each call spins up a fresh `httpx.AsyncClient` to avoid stale connections; callers should rely on the `.close()` no-op to match the existing service pattern.
- The `extract` method polls for up to 45 iterations, sleeping two seconds between checks. Errors are surfaced as `FirecrawlError` exceptions with the raw payload attached.
- When Firecrawl returns a `data` object directly (no `id`), the helper passes that straight back to avoid unnecessary polling.

## Usage

```python
client = FirecrawlClient()
try:
    payload, meta = await client.extract(
        [inventory_url],
        prompt=PROMPT_TEXT,
        schema=JSON_SCHEMA,
        scrape_options={"maxAge": 0}
    )
finally:
    await client.close()
```

All higher-level services (e.g., the scraping service and CLI scripts) rely on this helper; treat it as the single integration point for Firecrawl and expand it when new API features are needed.
