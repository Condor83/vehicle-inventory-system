"""Thin Firecrawl API client used by scraping services."""
from __future__ import annotations

import asyncio
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings


class FirecrawlError(Exception):
    """Raised when Firecrawl returns an unexpected response."""


class FirecrawlClient:
    """Simple async client wrapper around the Firecrawl REST API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
    ) -> None:
        if api_key is None:
            api_key = settings.FIRECRAWL_API_KEY
        if not api_key:
            raise FirecrawlError("Firecrawl API key not configured.")

        self._api_key = api_key
        self._base_url = (base_url or settings.FIRECRAWL_API_URL).rstrip("/")
        self._timeout = timeout or settings.SCRAPING_TIMEOUT

    async def close(self) -> None:
        """Compat shim; no-op because clients are created per request."""
        return None

    async def scrape(self, url: str, **options: Any) -> Dict[str, Any]:
        """
        Call the /scrape endpoint.

        Args:
            url: Target URL.
            options: Extra payload keys (formats, actions, etc.).
        """
        payload: Dict[str, Any] = {"url": url}
        if options:
            payload.update(options)

        async with httpx.AsyncClient(
            timeout=self._timeout,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
        ) as client:
            response = await client.post(f"{self._base_url}/v2/scrape", json=payload)
        data = _validate_response(response)
        return data

    async def extract(
        self,
        urls: List[str],
        *,
        prompt: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
        scrape_options: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Call the /extract endpoint and wait for completion.

        Args:
            urls: List of urls or patterns to extract from.
            prompt: Natural language extraction prompt.
            schema: Optional JSON schema dict.
            scrape_options: Additional scrape options forwarded to Firecrawl.
        """
        payload: Dict[str, Any] = {"urls": urls}
        if prompt:
            payload["prompt"] = prompt
        if schema:
            payload["schema"] = schema
        if scrape_options:
            payload["scrapeOptions"] = scrape_options

        async with httpx.AsyncClient(
            timeout=self._timeout,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
        ) as client:
            start_response = await client.post(
                f"{self._base_url}/v2/extract", json=payload
            )
            start_data = start_response.json()
        if not start_data.get("success"):
            raise FirecrawlError(
                f"Firecrawl extract failed to start: {start_data.get('error') or start_data}"
            )

        job_id = start_data.get("id")
        if not job_id:
            data = start_data.get("data")
            if isinstance(data, dict):
                return data, start_data
            raise FirecrawlError("Firecrawl extract response missing job id.")

        # Poll until job completes. Firecrawl jobs typically finish quickly, but
        # we cap retries to avoid runaway loops.
        status_url = f"{self._base_url}/v2/extract/{job_id}"

        for _ in range(45):
            async with httpx.AsyncClient(
                timeout=self._timeout,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
            ) as client:
                status_response = await client.get(status_url)
            status_payload = status_response.json()
            status = status_payload.get("status")
            if status in {"completed", "failed"}:
                if status == "failed":
                    raise FirecrawlError(
                        f"Firecrawl extract failed: {status_payload.get('error')}"
                    )
                data = status_payload.get("data") or {}
                if not isinstance(data, dict):
                    data = {}
                return data, status_payload
            await asyncio.sleep(2)
        raise FirecrawlError("Timed out waiting for Firecrawl extract completion.")


def _validate_response(response: httpx.Response) -> Dict[str, Any]:
    """Basic success/shape validation for scrape responses."""
    try:
        payload = response.json()
    except ValueError as exc:  # pragma: no cover - defensive
        raise FirecrawlError(f"Invalid JSON from Firecrawl: {exc}") from exc

    if not payload.get("success"):
        raise FirecrawlError(f"Firecrawl scrape failed: {payload}")

    data = payload.get("data")
    if not isinstance(data, dict):
        raise FirecrawlError("Firecrawl scrape payload missing 'data' object.")
    return data
