"""Scraping service for vehicle inventory data."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import quote, urljoin

from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.models import (
    Dealer,
    Vehicle,
    DealerInventory,
    ScrapingLog,
    PriceHistory,
    ScrapingStatus,
    ScrapingType,
    InventoryStatus,
)
from app.services.firecrawl_client import FirecrawlClient, FirecrawlError
from app.services.html_parsers import parse_inventory_html, parse_vdp_html
from app.services.url_patterns import (
    DealerBackendType,
    URLPatternConfig,
    generate_inventory_url,
    format_model_name,
)

logger = logging.getLogger(__name__)

DEFAULT_MAKE = "Toyota"
HTML_MAX_AGE_SECONDS = 900
VDP_MAX_AGE_SECONDS = 600
MAX_CANDIDATE_INVENTORY_URLS = 5


def _truncate_string(value: Optional[str], max_length: int) -> Optional[str]:
    if value is None:
        return None
    value = str(value)
    if len(value) <= max_length:
        return value
    return value[:max_length]


VEHICLE_STRING_LIMITS = {
    "trim": 100,
    "body_style": 50,
    "engine": 255,
    "transmission": 100,
    "drivetrain": 50,
    "fuel_type": 50,
    "exterior_color": 100,
    "interior_color": 100,
}


class ScrapingService:
    """Service for scraping dealer websites."""

    def __init__(self, db: Session):
        self.db = db

    async def scrape_dealer(
        self,
        dealer_id: int,
        job_id: str,
        scraping_type: ScrapingType,
        target_make: Optional[str] = None,
        target_model: Optional[str] = None,
        target_vin: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Main method to scrape dealer inventory."""
        scraping_log = (
            self.db.query(ScrapingLog)
            .filter(ScrapingLog.job_id == job_id)
            .first()
        )
        if not scraping_log:
            return None

        scraping_log.status = ScrapingStatus.RUNNING
        scraping_log.started_at = datetime.now(timezone.utc)
        self.db.commit()

        firecrawl_client: Optional[FirecrawlClient] = None
        result_payload: Optional[Dict[str, Any]] = None
        resolved_target_url: Optional[str] = None

        resolved_make = target_make or scraping_log.target_make or DEFAULT_MAKE
        resolved_model = target_model or scraping_log.target_model

        try:
            dealer = self.db.query(Dealer).filter(Dealer.id == dealer_id).first()
            if not dealer:
                raise ValueError(f"Dealer {dealer_id} not found")

            base_target_url = self._build_target_url(
                dealer,
                scraping_type,
                resolved_make,
                resolved_model,
                target_vin,
            )

            candidate_urls = self._candidate_inventory_urls(
                dealer,
                base_target_url,
                resolved_make,
                resolved_model,
            )

            firecrawl_client = FirecrawlClient()

            if scraping_type == ScrapingType.INVENTORY_LIST:
                result_payload, resolved_target_url = await self._scrape_inventory_list(
                    dealer,
                    candidate_urls,
                    resolved_make,
                    resolved_model,
                    firecrawl_client,
                )
            elif scraping_type == ScrapingType.VEHICLE_DETAIL and target_vin:
                # Single VDP scrape
                resolved_target_url = candidate_urls[0] if candidate_urls else base_target_url
                result_payload = await self._scrape_vehicle_detail(
                    dealer,
                    resolved_target_url,
                    target_vin,
                    firecrawl_client,
                )
            else:
                result_payload = await self._scrape_full_site(dealer)
                resolved_target_url = dealer.homepage_url

            if result_payload is None:
                raise RuntimeError("Scraping did not return a result payload")

            scraping_log.target_url = resolved_target_url
            scraping_log.firecrawl_credits_used = result_payload.get("tokens_total", 0)

            await self._process_scraping_results(dealer, result_payload, scraping_log)

            scraping_log.status = ScrapingStatus.SUCCESS
            scraping_log.completed_at = datetime.now(timezone.utc)
            scraping_log.calculate_duration()
            dealer.last_scraped_at = datetime.now(timezone.utc)

        except Exception as exc:  # pragma: no cover - defensive logging
            logger.exception("Scrape failed for dealer_id=%s job_id=%s", dealer_id, job_id)
            scraping_log.status = ScrapingStatus.FAILED
            scraping_log.error_message = str(exc)
            scraping_log.error_count += 1
            scraping_log.completed_at = datetime.now(timezone.utc)
            scraping_log.calculate_duration()
        finally:
            self.db.commit()
            if firecrawl_client:
                await firecrawl_client.close()
        return result_payload

    def _build_target_url(
        self,
        dealer: Dealer,
        scraping_type: ScrapingType,
        target_make: Optional[str],
        target_model: Optional[str],
        target_vin: Optional[str],
    ) -> Optional[str]:
        """Render the highest-priority dealer URL template for the requested scrape."""

        config = dealer.scraping_config or {}
        make_value = target_make or DEFAULT_MAKE
        model_value = target_model or ""

        if scraping_type == ScrapingType.VEHICLE_DETAIL and target_vin:
            template = config.get("vehicle_url_template") or dealer.vehicle_url_template
            url = self._render_template(
                template,
                dealer,
                make_value=make_value,
                model_value=model_value,
                vin=target_vin,
            )
            if url:
                return url

            for alt_template in config.get("vehicle_urls", []):
                url = self._render_template(
                    alt_template,
                    dealer,
                    make_value=make_value,
                    model_value=model_value,
                    vin=target_vin,
                )
                if url:
                    return url

            return dealer.homepage_url

        if scraping_type == ScrapingType.INVENTORY_LIST:
            template = config.get("inventory_url_template") or dealer.inventory_url_template
            if template:
                urls = self._format_template_urls(dealer, template, make_value, model_value)
                if urls:
                    return urls[0]

            alt_inventory_urls = config.get("inventory_urls") or config.get("alternate_inventory_urls") or []
            for candidate in alt_inventory_urls:
                url = self._render_template(
                    candidate,
                    dealer,
                    make_value=make_value,
                    model_value=model_value,
                )
                if url:
                    return url

            return dealer.homepage_url

        return dealer.homepage_url

    def _determine_backend_type(self, dealer: Dealer) -> DealerBackendType:
        backend_label = (dealer.backend_type or "UNKNOWN").upper()
        try:
            return DealerBackendType[backend_label]
        except KeyError:
            return DealerBackendType.UNKNOWN

    def _candidate_inventory_urls(
        self,
        dealer: Dealer,
        base_target_url: Optional[str],
        target_make: Optional[str],
        target_model: Optional[str],
    ) -> List[str]:
        urls: List[str] = []
        seen: set[str] = set()
        make_value = target_make or DEFAULT_MAKE
        model_value = target_model or ""

        def append_url(candidate: Optional[str]) -> None:
            if not candidate:
                return
            if not candidate.startswith("http"):
                candidate = self._ensure_absolute_url(dealer.homepage_url, candidate)
            if candidate not in seen:
                urls.append(candidate)
                seen.add(candidate)

        append_url(base_target_url)

        config = dealer.scraping_config or {}

        template = config.get("inventory_url_template") or dealer.inventory_url_template
        if template:
            for formatted in self._format_template_urls(
                dealer,
                template,
                target_make,
                target_model,
            ):
                append_url(formatted)

        extra_urls = config.get("inventory_urls") or config.get("alternate_inventory_urls") or []
        for candidate in extra_urls:
            formatted = self._render_template(
                candidate,
                dealer,
                make_value=make_value,
                model_value=model_value,
            )
            append_url(formatted)

        backend_type = self._determine_backend_type(dealer)
        if target_model:
            generated_urls = generate_inventory_url(
                dealer.homepage_url,
                backend_type,
                target_model,
                inventory_type="new",
                dealer_code=dealer.code,
            )
            for url in generated_urls:
                append_url(url)

        append_url(dealer.homepage_url)

        return urls[:MAX_CANDIDATE_INVENTORY_URLS]

    def _build_template_context(
        self,
        dealer: Dealer,
        *,
        make_value: str,
        model_value: str,
        vin: Optional[str] = None,
    ) -> Dict[str, str]:
        model_slug = format_model_name(model_value, "hyphen") if model_value else ""
        config = dealer.scraping_config or {}
        geo_config = config.get("geo") or {}

        city_raw = (dealer.city or geo_config.get("city") or "").strip()
        state_raw = (dealer.state or geo_config.get("state") or "").strip()
        zip_code = (dealer.zip_code or geo_config.get("zip") or geo_config.get("postal_code") or "").strip()
        city_code = geo_config.get("city_code") or zip_code

        city_slug = city_raw.lower().replace(" ", "-") if city_raw else ""
        city_plus = city_raw.replace(" ", "+") if city_raw else ""
        city_underscore = city_raw.lower().replace(" ", "_") if city_raw else ""
        city_encoded = quote(city_raw) if city_raw else ""

        state_lower = state_raw.lower() if state_raw else ""
        state_upper = state_raw.upper() if state_raw else ""
        state_slug = state_lower.replace(" ", "-") if state_lower else ""

        context: Dict[str, str] = {
            "make": make_value,
            "make_lower": make_value.lower(),
            "model": model_value,
            "model_lower": model_value.lower(),
            "model_slug": model_slug,
            "model_underscore": format_model_name(model_value, "underscore") if model_value else "",
            "model_plus": format_model_name(model_value, "space_plus") if model_value else "",
            "model_encoded": format_model_name(model_value, "space_encoded") if model_value else "",
            "model_series": model_slug.replace("-", "") if model_slug else "",
            "body_style": URLPatternConfig.BODY_STYLES.get(model_slug, ""),
            "dealer_code": dealer.code or "",
            "vin": vin or "",
            "VIN": (vin or "").upper(),
            "vin_lower": (vin or "").lower(),
            "homepage_url": dealer.homepage_url or "",
            "zip_code": zip_code,
            "postal_code": zip_code,
            "city_code": city_code,
        }

        if model_value:
            context.update(
                {
                    "model_name": model_value,
                    "model_name_lower": model_value.lower(),
                    "model_name_slug": model_slug,
                    "model_name_plus": context.get("model_plus", ""),
                    "model_name_encoded": context.get("model_encoded", ""),
                }
            )

        if city_raw:
            context.update(
                {
                    "city": city_slug or city_raw,
                    "city_raw": city_raw,
                    "city_lower": city_raw.lower(),
                    "city_title": city_raw.title(),
                    "city_slug": city_slug,
                    "city_plus": city_plus,
                    "city_underscore": city_underscore,
                    "city_encoded": city_encoded,
                }
            )

        if state_raw:
            context.update(
                {
                    "state": state_lower or state_upper,
                    "state_raw": state_raw,
                    "state_lower": state_lower,
                    "state_upper": state_upper,
                    "state_slug": state_slug,
                    "state_code": state_upper,
                }
            )

        if city_raw and state_lower:
            context["city_state_slug"] = f"{city_slug}-{state_lower}"
            context["city_state_plus"] = f"{city_plus}+{state_upper}" if state_upper else ""

        return context

    def _render_template(
        self,
        template: Optional[str],
        dealer: Dealer,
        *,
        make_value: str,
        model_value: str,
        vin: Optional[str] = None,
    ) -> Optional[str]:
        if not template:
            return None
        context = self._build_template_context(
            dealer,
            make_value=make_value,
            model_value=model_value,
            vin=vin,
        )
        try:
            rendered = template.format(**context)
        except KeyError:
            return None
        return self._ensure_absolute_url(dealer.homepage_url, rendered)

    def _format_template_urls(
        self,
        dealer: Dealer,
        template: str,
        target_make: Optional[str],
        target_model: Optional[str],
    ) -> List[str]:
        make_value = target_make or DEFAULT_MAKE
        model_value = target_model or ""
        url = self._render_template(
            template,
            dealer,
            make_value=make_value,
            model_value=model_value,
        )
        return [url] if url else []

    @staticmethod
    def _ensure_absolute_url(base_url: str, candidate: str) -> str:
        if candidate.startswith("http://") or candidate.startswith("https://"):
            return candidate
        return urljoin(base_url if base_url.endswith("/") else f"{base_url}/", candidate.lstrip("/"))

    async def _scrape_inventory_list(
        self,
        dealer: Dealer,
        candidate_urls: Sequence[str],
        target_make: Optional[str],
        target_model: Optional[str],
        client: FirecrawlClient,
    ) -> Tuple[Dict[str, Any], Optional[str]]:
        backend_type = self._determine_backend_type(dealer)
        tokens_total = 0
        pages_scraped = 0
        requests_made = 0
        vehicles: List[Dict[str, Any]] = []
        chosen_url: Optional[str] = None

        make_value = target_make or DEFAULT_MAKE
        model_value = target_model or ""

        for url in list(candidate_urls)[:MAX_CANDIDATE_INVENTORY_URLS]:
            try:
                payload = await client.scrape(
                    url,
                    formats=["html"],
                    onlyMainContent=False,
                    maxAge=HTML_MAX_AGE_SECONDS,
                )
            except FirecrawlError as exc:
                logger.debug("HTML scrape failed for %s (%s): %s", dealer.code, url, exc)
                continue

            requests_made += 1
            pages_scraped += 1
            tokens_total += self._extract_tokens_from_payload(payload)

            html_content = ""
            if isinstance(payload, dict):
                html_content = (
                    payload.get("html")
                    or payload.get("content")
                    or payload.get("markdown")
                    or ""
                )

            if not html_content:
                continue

            parsed = parse_inventory_html(html_content, backend_type, base_url=url)
            normalized = [
                self._normalize_vehicle_dict(
                    entry,
                    backend_type,
                    source="html_list",
                    default_make=make_value,
                    default_model=model_value,
                )
                for entry in parsed
            ]
            normalized = [item for item in normalized if item.get("vin") or item.get("url")]
            if normalized:
                vehicles = normalized
                chosen_url = url
                break

        if not chosen_url and candidate_urls:
            fallback_url = candidate_urls[0]
            logger.info(
                "Falling back to Firecrawl extract for dealer %s via %s",
                dealer.code,
                fallback_url,
            )
            extracted, extract_tokens = await self._run_inventory_extract(
                fallback_url,
                backend_type,
                make_value,
                model_value,
                client,
            )
            tokens_total += extract_tokens
            if extracted:
                vehicles = extracted
                chosen_url = fallback_url

        vehicles = self._deduplicate_vehicles(vehicles)

        backfill_stats = await self._backfill_missing_details(
            vehicles,
            backend_type,
            client,
            default_make=make_value,
            default_model=model_value,
        )
        tokens_total += backfill_stats["tokens_used"]
        pages_scraped += backfill_stats["pages_scraped"]
        requests_made += backfill_stats["requests_made"]

        result = {
            "vehicles": vehicles,
            "pages_scraped": pages_scraped,
            "requests_made": requests_made,
            "tokens_used": tokens_total,
            "tokens_total": tokens_total,
            "target_make": make_value,
            "target_model": model_value,
        }
        return result, chosen_url or (candidate_urls[0] if candidate_urls else dealer.homepage_url)

    async def _scrape_vehicle_detail(
        self,
        dealer: Dealer,
        target_url: str,
        vin: str,
        client: FirecrawlClient,
    ) -> Dict[str, Any]:
        backend_type = self._determine_backend_type(dealer)
        payload = await client.scrape(
            target_url,
            formats=["html"],
            onlyMainContent=False,
            maxAge=VDP_MAX_AGE_SECONDS,
        )
        tokens_used = self._extract_tokens_from_payload(payload)
        html_content = ""
        if isinstance(payload, dict):
            html_content = (
                payload.get("html")
                or payload.get("content")
                or payload.get("markdown")
                or ""
            )
        parsed_vehicle = {}
        if html_content:
            parsed_vehicle = parse_vdp_html(html_content)
        normalized = self._normalize_vehicle_dict(
            {**parsed_vehicle, "url": target_url, "vin": vin},
            backend_type,
            source="vdp_html",
        )
        return {
            "vehicles": [normalized],
            "pages_scraped": 1,
            "requests_made": 1,
            "tokens_used": tokens_used,
            "tokens_total": tokens_used,
        }

    async def _scrape_full_site(self, dealer: Dealer) -> Dict[str, Any]:
        return {
            "vehicles": [],
            "pages_scraped": 0,
            "requests_made": 0,
            "tokens_used": 0,
            "tokens_total": 0,
            "target_make": DEFAULT_MAKE,
            "target_model": "",
        }

    async def _run_inventory_extract(
        self,
        url: str,
        backend_type: DealerBackendType,
        make_value: str,
        model_value: str,
        client: FirecrawlClient,
    ) -> Tuple[List[Dict[str, Any]], int]:
        schema = self._inventory_extract_schema()
        prompt = self._inventory_extract_prompt(backend_type, make_value, model_value)
        data, meta = await client.extract(
            [url],
            prompt=prompt,
            schema=schema,
            scrape_options={
                "maxAge": 0,
                "onlyMainContent": False,
                "formats": ["markdown"],
            },
        )
        tokens_used = self._extract_tokens_from_meta(meta)
        vehicles_payload: List[Dict[str, Any]] = []
        if isinstance(data, dict):
            if isinstance(data.get("vehicles"), list):
                vehicles_payload = data["vehicles"]
            elif isinstance(data.get("results"), list):
                vehicles_payload = data["results"]
            else:
                vehicles_payload = [data]
        elif isinstance(data, list):
            vehicles_payload = data

        normalized = [
            self._normalize_vehicle_dict(
                entry,
                backend_type,
                source="extract",
                default_make=make_value,
                default_model=model_value,
            )
            for entry in vehicles_payload
        ]
        normalized = [item for item in normalized if item]
        return normalized, tokens_used

    async def _run_vdp_extract(
        self,
        url: str,
        backend_type: DealerBackendType,
        client: FirecrawlClient,
        default_make: Optional[str] = None,
        default_model: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], int]:
        schema = self._vdp_extract_schema()
        prompt = self._vdp_extract_prompt(backend_type, default_make or DEFAULT_MAKE, default_model)
        data, meta = await client.extract(
            [url],
            prompt=prompt,
            schema=schema,
            scrape_options={
                "maxAge": 0,
                "onlyMainContent": False,
                "formats": ["markdown"],
            },
        )
        tokens_used = self._extract_tokens_from_meta(meta)
        entries: List[Dict[str, Any]] = []
        if isinstance(data, dict):
            if isinstance(data.get("vehicles"), list):
                entries = data["vehicles"]
            elif isinstance(data.get("vehicle"), dict):
                entries = [data["vehicle"]]
            else:
                entries = [data]
        elif isinstance(data, list):
            entries = data
        entry = entries[0] if entries else {}
        entry["url"] = url
        normalized = self._normalize_vehicle_dict(
            entry,
            backend_type,
            source="vdp_extract",
            default_make=default_make,
            default_model=default_model,
        )
        return normalized, tokens_used

    async def _backfill_missing_details(
        self,
        vehicles: List[Dict[str, Any]],
        backend_type: DealerBackendType,
        client: FirecrawlClient,
        *,
        default_make: Optional[str] = None,
        default_model: Optional[str] = None,
    ) -> Dict[str, int]:
        tokens_used = 0
        pages_scraped = 0
        requests_made = 0

        for vehicle in vehicles:
            needs_vin = not vehicle.get("vin")
            needs_price = vehicle.get("advertised_price") is None
            if not (needs_vin or needs_price):
                continue

            url = vehicle.get("url")
            if not url:
                continue

            html_payload: Optional[Dict[str, Any]] = None
            try:
                html_payload = await client.scrape(
                    url,
                    formats=["html"],
                    onlyMainContent=False,
                    maxAge=VDP_MAX_AGE_SECONDS,
                )
            except FirecrawlError as exc:
                logger.debug("VDP HTML scrape failed for %s: %s", url, exc)

            if html_payload:
                requests_made += 1
                pages_scraped += 1
                tokens_used += self._extract_tokens_from_payload(html_payload)
                html_content = (
                    html_payload.get("html")
                    or html_payload.get("content")
                    or html_payload.get("markdown")
                    or ""
                )
                if html_content:
                    parsed = parse_vdp_html(html_content)
                    parsed["url"] = url
                    normalized = self._normalize_vehicle_dict(
                        parsed,
                        backend_type,
                        source="vdp_html",
                        default_make=default_make,
                        default_model=default_model,
                    )
                    self._merge_vehicle_dict(vehicle, normalized)

            needs_vin = not vehicle.get("vin")
            needs_price = vehicle.get("advertised_price") is None
            if not (needs_vin or needs_price):
                continue

            try:
                extracted_entry, extract_tokens = await self._run_vdp_extract(
                    url,
                    backend_type,
                    client,
                    default_make=default_make,
                    default_model=default_model,
                )
            except FirecrawlError as exc:
                logger.debug("VDP extract failed for %s: %s", url, exc)
                continue

            tokens_used += extract_tokens
            if extracted_entry:
                self._merge_vehicle_dict(vehicle, extracted_entry)

        return {
            "tokens_used": tokens_used,
            "pages_scraped": pages_scraped,
            "requests_made": requests_made,
        }

    def _normalize_vehicle_dict(
        self,
        raw: Dict[str, Any],
        backend_type: DealerBackendType,
        *,
        source: str,
        default_make: Optional[str] = None,
        default_model: Optional[str] = None,
    ) -> Dict[str, Any]:
        data = dict(raw or {})
        extra = data.pop("data", {}) or {}
        for key, value in extra.items():
            data.setdefault(key, value)

        result: Dict[str, Any] = {}

        vin_value = data.get("vin") or data.get("VIN")
        if vin_value:
            result["vin"] = str(vin_value).strip().upper()

        url_value = data.get("url") or data.get("vehicle_url") or data.get("detail_url")
        if url_value:
            result["url"] = url_value

        stock_value = data.get("stock_number") or data.get("stockNumber") or data.get("stock")
        result["stock_number"] = _truncate_string(stock_value, 100)
        make_value = data.get("make") or default_make or DEFAULT_MAKE
        result["make"] = make_value
        model_value = data.get("model") or default_model or ""
        if model_value:
            result["model"] = model_value

        year_value = data.get("year") or data.get("model_year")
        if year_value:
            try:
                result["year"] = int(str(year_value).split(".")[0])
            except (ValueError, TypeError):
                pass

        trim_value = data.get("trim") or data.get("series")
        if trim_value:
            result["trim"] = trim_value

        price_value = (
            data.get("advertised_price")
            or data.get("price")
            or data.get("msrp")
            or data.get("sale_price")
            or data.get("internet_price")
        )
        decimal_price = self._normalize_decimal(price_value)
        if decimal_price is not None:
            result["advertised_price"] = decimal_price

        mappings = {
            "exterior_color": "exterior_color",
            "exteriorColor": "exterior_color",
            "interior_color": "interior_color",
            "interiorColor": "interior_color",
            "engine": "engine",
            "drivetrain": "drivetrain",
            "drive_type": "drivetrain",
            "transmission": "transmission",
            "body_style": "body_style",
            "fuel_type": "fuel_type",
            "mileage": "mileage",
            "odometer": "mileage",
            "images": "images",
            "image_urls": "images",
        }
        for source_key, dest_key in mappings.items():
            value = data.get(source_key)
            if value is None:
                continue
            if dest_key == "images" and isinstance(value, str):
                value = [value]
            result.setdefault(dest_key, value)

        status_value = data.get("status") or data.get("status_raw") or data.get("availability")
        if status_value:
            normalized_status = self._normalize_status(status_value)
            if normalized_status:
                result["status"] = normalized_status
            result["status_raw"] = status_value

        result["source"] = source
        result["backend_type"] = backend_type.value
        return result

    def _merge_vehicle_dict(self, target: Dict[str, Any], incoming: Dict[str, Any]) -> None:
        for key, value in incoming.items():
            if key == "source" or value in (None, "", [], {}):
                continue
            if key == "advertised_price":
                if target.get("advertised_price") is None:
                    target["advertised_price"] = value
                continue
            if key == "images":
                existing = target.get("images") or []
                if isinstance(existing, list):
                    merged = list(existing)
                    for item in value:
                        if item not in merged:
                            merged.append(item)
                    target["images"] = merged
                continue
            if key == "status" and isinstance(value, InventoryStatus):
                target["status"] = value
                continue
            if key not in target or target[key] in (None, "", [], {}):
                target[key] = value

    def _deduplicate_vehicles(self, vehicles: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
        deduped: Dict[str, Dict[str, Any]] = {}
        no_vin_entries: List[Dict[str, Any]] = []
        for entry in vehicles:
            vin = entry.get("vin")
            if vin:
                if vin in deduped:
                    self._merge_vehicle_dict(deduped[vin], entry)
                else:
                    deduped[vin] = dict(entry)
            else:
                no_vin_entries.append(dict(entry))
        deduped_list = list(deduped.values())
        deduped_list.extend(no_vin_entries)
        return deduped_list

    def _normalize_decimal(self, value: Any) -> Optional[Decimal]:
        if value is None:
            return None
        if isinstance(value, Decimal):
            return value
        if isinstance(value, (int, float)):
            return Decimal(str(value))
        if isinstance(value, str):
            cleaned = value.replace("$", "").replace(",", "").strip()
            if not cleaned:
                return None
            try:
                return Decimal(cleaned)
            except (InvalidOperation, ValueError):
                return None
        return None

    def _normalize_status(self, value: Any) -> Optional[InventoryStatus]:
        if isinstance(value, InventoryStatus):
            return value
        if not value:
            return None
        text = str(value).strip().lower()
        if not text:
            return None
        if "sold" in text or "unavailable" in text:
            return InventoryStatus.SOLD
        if "transit" in text or "arriving" in text or "in route" in text:
            return InventoryStatus.IN_TRANSIT
        if "production" in text or "build" in text or "factory" in text:
            return InventoryStatus.PENDING
        if "reserved" in text or "deposit" in text or "hold" in text:
            return InventoryStatus.HOLD
        if "available" in text or "in stock" in text:
            return InventoryStatus.AVAILABLE
        return None

    def _sanitize_vehicle_strings(self, data: Dict[str, Any]) -> None:
        """Clamp vehicle string fields to their column limits."""
        if not isinstance(data, dict):
            return
        for field, limit in VEHICLE_STRING_LIMITS.items():
            value = data.get(field)
            if value is None:
                continue
            if not isinstance(value, str):
                value = str(value)
            value = value.strip()
            if len(value) > limit:
                value = value[:limit]
            data[field] = value

    def _inventory_extract_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "vehicles": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "vin": {"type": "string"},
                            "stock_number": {"type": "string"},
                            "make": {"type": "string"},
                            "model": {"type": "string"},
                            "year": {"oneOf": [{"type": "integer"}, {"type": "string"}]},
                            "trim": {"type": "string"},
                            "advertised_price": {"type": ["number", "string"]},
                            "price": {"type": ["number", "string"]},
                            "sale_price": {"type": ["number", "string"]},
                            "internet_price": {"type": ["number", "string"]},
                            "exterior_color": {"type": "string"},
                            "interior_color": {"type": "string"},
                            "engine": {"type": "string"},
                            "drivetrain": {"type": "string"},
                            "transmission": {"type": "string"},
                            "status": {"type": "string"},
                            "url": {"type": "string"},
                            "detail_url": {"type": "string"},
                        },
                    },
                }
            },
            "required": ["vehicles"],
        }

    def _inventory_extract_prompt(
        self,
        backend_type: DealerBackendType,
        make_value: str,
        model_value: str,
    ) -> str:
        base_prompt = (
            f"Extract every {make_value} {model_value or 'vehicle'} listed on this dealer inventory page. "
            "Return an array named 'vehicles' where each item includes VIN, stock number, full detail URL, "
            "numeric advertised price, status text (sold, in transit, in production, available), exterior/interior colors, "
            "engine, drivetrain, transmission, and trim."
        )
        if backend_type == DealerBackendType.CDK_GLOBAL:
            base_prompt += " Price may appear as TSRP or Total SRP within pricing widgets."
        elif backend_type == DealerBackendType.DEALER_SOCKET:
            base_prompt += " Look for VINs in data attributes or hidden fields often rendered in DealerSocket pages."
        elif backend_type == DealerBackendType.DEALERON:
            base_prompt += " DealerOn pages often store VIN and price in data-ag-* attributes; include those values."
        return base_prompt

    def _vdp_extract_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "vin": {"type": "string"},
                "advertised_price": {"type": ["number", "string"]},
                "price": {"type": ["number", "string"]},
                "stock_number": {"type": "string"},
                "exterior_color": {"type": "string"},
                "interior_color": {"type": "string"},
                "engine": {"type": "string"},
                "drivetrain": {"type": "string"},
                "transmission": {"type": "string"},
                "status": {"type": "string"},
                "url": {"type": "string"},
            },
        }

    def _vdp_extract_prompt(
        self,
        backend_type: DealerBackendType,
        make_value: str,
        model_value: Optional[str],
    ) -> str:
        prompt = (
            f"Extract the complete details for this {make_value} {model_value or ''} vehicle detail page. "
            "Return a single object with VIN, numeric advertised price, stock number, exterior/interior colors, "
            "engine, drivetrain, transmission, and status text indicating sold, in transit, or in production when present."
        )
        if backend_type == DealerBackendType.CDK_GLOBAL:
            prompt += " Pricing may be labeled as TSRP or Total Suggested Retail Price."
        return prompt

    def _extract_tokens_from_payload(self, payload: Optional[Dict[str, Any]]) -> int:
        if not isinstance(payload, dict):
            return 0
        for key in ("tokensUsed", "tokens_used"):
            value = payload.get(key)
            if isinstance(value, (int, float)):
                return int(value)
        metadata = payload.get("metadata") or payload.get("usage") or {}
        for key in ("tokensUsed", "totalTokens", "tokens"):
            value = metadata.get(key)
            if isinstance(value, (int, float)):
                return int(value)
        usage = metadata.get("usage") if isinstance(metadata, dict) else None
        if isinstance(usage, dict):
            for key in ("tokensUsed", "totalTokens", "tokens"):
                value = usage.get(key)
                if isinstance(value, (int, float)):
                    return int(value)
        return 0

    def _extract_tokens_from_meta(self, meta: Optional[Dict[str, Any]]) -> int:
        if not isinstance(meta, dict):
            return 0
        for key in ("tokensUsed", "tokens_used", "totalTokens"):
            value = meta.get(key)
            if isinstance(value, (int, float)):
                return int(value)
        data_section = meta.get("data")
        if isinstance(data_section, dict):
            for key in ("tokensUsed", "tokens_used", "totalTokens"):
                value = data_section.get(key)
                if isinstance(value, (int, float)):
                    return int(value)
        usage = meta.get("usage") or meta.get("usageStats")
        if isinstance(usage, dict):
            for key in ("tokensUsed", "totalTokens", "tokens"):
                value = usage.get(key)
                if isinstance(value, (int, float)):
                    return int(value)
        return 0

    async def _process_scraping_results(
        self,
        dealer: Dealer,
        results: Dict[str, Any],
        scraping_log: ScrapingLog,
    ) -> None:
        vehicles_data = results.get("vehicles", [])

        vehicles_found = len(vehicles_data)
        vehicles_added = 0
        vehicles_updated = 0
        prices_updated = 0

        default_make = results.get("target_make") or scraping_log.target_make or DEFAULT_MAKE
        default_model = results.get("target_model") or scraping_log.target_model

        for vehicle_data in vehicles_data:
            vehicle_data = dict(vehicle_data or {})
            self._sanitize_vehicle_strings(vehicle_data)
            vin = vehicle_data.get("vin")
            if not vin:
                continue

            vin = vin.upper().strip()

            vehicle = self.db.query(Vehicle).filter(Vehicle.vin == vin).first()

            current_price = self._normalize_decimal(
                vehicle_data.get("advertised_price") or vehicle_data.get("price")
            )

            normalized_status = vehicle_data.get("status")
            if not isinstance(normalized_status, InventoryStatus):
                normalized_status = self._normalize_status(
                    vehicle_data.get("status") or vehicle_data.get("status_raw")
                )

            if not vehicle:
                vehicle = Vehicle(
                    vin=vin,
                    make=vehicle_data.get("make") or default_make or "Unknown",
                    model=vehicle_data.get("model") or default_model or "Unknown",
                    year=vehicle_data.get("year") or datetime.now().year,
                    trim=vehicle_data.get("trim"),
                    msrp=vehicle_data.get("msrp"),
                    body_style=vehicle_data.get("body_style"),
                    engine=vehicle_data.get("engine"),
                    transmission=vehicle_data.get("transmission"),
                    drivetrain=vehicle_data.get("drivetrain"),
                    fuel_type=vehicle_data.get("fuel_type"),
                    exterior_color=vehicle_data.get("exterior_color"),
                    interior_color=vehicle_data.get("interior_color"),
                    mileage=vehicle_data.get("mileage"),
                )
                self.db.add(vehicle)
                vehicles_added += 1
            else:
                self._update_vehicle_fields(vehicle, vehicle_data)

            inventory = (
                self.db.query(DealerInventory)
                .filter(
                    and_(
                        DealerInventory.dealer_id == dealer.id,
                        DealerInventory.vin == vin,
                    )
                )
                .first()
            )

            if not inventory:
                inventory = DealerInventory(
                    dealer_id=dealer.id,
                    vin=vin,
                    stock_number=vehicle_data.get("stock_number"),
                    status=normalized_status or InventoryStatus.AVAILABLE,
                    advertised_price=current_price,
                    internet_price=self._normalize_decimal(vehicle_data.get("internet_price")),
                    special_price=self._normalize_decimal(vehicle_data.get("special_price")),
                    dealer_discount=self._normalize_decimal(vehicle_data.get("dealer_discount")),
                    manufacturer_rebates=self._normalize_decimal(vehicle_data.get("manufacturer_rebates")),
                    special_offers=json.dumps(vehicle_data.get("special_offers", [])),
                    vehicle_url=vehicle_data.get("url"),
                    image_urls=json.dumps(vehicle_data.get("images", [])),
                    is_certified=vehicle_data.get("is_certified", False),
                    is_featured=vehicle_data.get("is_featured", False),
                    has_photos=len(vehicle_data.get("images", [])) > 0,
                )
                inventory.vehicle = vehicle
                inventory.calculate_price_deltas()
                self.db.add(inventory)
                vehicles_added += 1
            else:
                old_price = inventory.advertised_price
                if current_price and current_price != old_price:
                    inventory.advertised_price = current_price
                    inventory.last_price_update = datetime.now(timezone.utc)
                    prices_updated += 1

                    price_change = (
                        current_price - old_price
                        if old_price is not None
                        else None
                    )
                    price_change_percentage = (
                        (price_change / old_price * 100)
                        if old_price and price_change
                        else None
                    )

                    price_history = PriceHistory(
                        dealer_id=dealer.id,
                        vin=vin,
                        advertised_price=current_price,
                        previous_price=old_price,
                        price_change=price_change,
                        price_change_percentage=price_change_percentage,
                        special_offers=inventory.special_offers,
                    )
                    self.db.add(price_history)

                if vehicle_data.get("stock_number"):
                    inventory.stock_number = vehicle_data["stock_number"]
                if vehicle_data.get("url"):
                    inventory.vehicle_url = vehicle_data["url"]
                if vehicle_data.get("images"):
                    inventory.image_urls = json.dumps(vehicle_data.get("images", []))
                    inventory.has_photos = True
                if normalized_status:
                    inventory.status = normalized_status
                inventory.internet_price = self._normalize_decimal(
                    vehicle_data.get("internet_price")
                ) or inventory.internet_price
                inventory.special_price = self._normalize_decimal(
                    vehicle_data.get("special_price")
                ) or inventory.special_price
                inventory.special_offers = json.dumps(vehicle_data.get("special_offers", []))
                inventory.last_seen_date = datetime.now(timezone.utc)

                inventory.vehicle = vehicle
                inventory.calculate_price_deltas()
                vehicles_updated += 1

        scraping_log.vehicles_found = vehicles_found
        scraping_log.vehicles_added = vehicles_added
        scraping_log.vehicles_updated = vehicles_updated
        scraping_log.prices_updated = prices_updated
        scraping_log.pages_scraped = results.get("pages_scraped", 0)
        scraping_log.requests_made = results.get("requests_made", 0)

    def _update_vehicle_fields(self, vehicle: Vehicle, vehicle_data: Dict[str, Any]) -> None:
        mapping = {
            "trim": "trim",
            "body_style": "body_style",
            "engine": "engine",
            "transmission": "transmission",
            "drivetrain": "drivetrain",
            "fuel_type": "fuel_type",
            "exterior_color": "exterior_color",
            "interior_color": "interior_color",
            "mileage": "mileage",
            "msrp": "msrp",
        }
        for key, attr in mapping.items():
            value = vehicle_data.get(key)
            if value is None:
                continue
            if attr == "mileage":
                try:
                    value = int(value)
                except (TypeError, ValueError):
                    continue
            elif attr in VEHICLE_STRING_LIMITS:
                if not isinstance(value, str):
                    value = str(value)
                value = value.strip()
                limit = VEHICLE_STRING_LIMITS[attr]
                if len(value) > limit:
                    value = value[:limit]
            if getattr(vehicle, attr) != value:
                setattr(vehicle, attr, value)
