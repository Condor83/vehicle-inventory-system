#!/usr/bin/env python3
"""Batch scrape multiple dealers and report Firecrawl token usage."""

import argparse
import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Sequence, Tuple
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

from app.core.database import SessionLocal
from app.models import Dealer, ScrapingLog, ScrapingStatus, ScrapingType
from app.services.scraping import ScrapingService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run batch scraping jobs")
    parser.add_argument("--limit", type=int, default=50, help="Number of dealers to scrape")
    parser.add_argument("--offset", type=int, default=0, help="Offset into dealer list")
    parser.add_argument(
        "--skip",
        type=str,
        default="",
        help="Comma-separated dealer codes to skip",
    )
    parser.add_argument("--make", type=str, default="Toyota", help="Target make")
    parser.add_argument("--model", type=str, default="Land Cruiser", help="Target model")
    return parser.parse_args()


def load_dealer_infos(limit: int, offset: int, skip_codes: Sequence[str]) -> List[Tuple[int, str, str]]:
    session = SessionLocal()
    try:
        query = session.query(Dealer.id, Dealer.code, Dealer.name).order_by(Dealer.id)
        if skip_codes:
            query = query.filter(~Dealer.code.in_(skip_codes))
        rows = query.offset(offset).limit(limit).all()
        return [(row.id, row.code, row.name) for row in rows]
    finally:
        session.close()


async def scrape_single(dealer_id: int, make: str, model: str) -> dict:
    session = SessionLocal()
    try:
        dealer: Optional[Dealer] = session.get(Dealer, dealer_id)
        if not dealer:
            return {
                "dealer_id": dealer_id,
                "dealer_code": None,
                "dealer_name": None,
                "status": "missing",
                "error": "Dealer not found",
            }

        job_id = f"batch_{dealer_id}_{uuid4()}"
        scraping_log = ScrapingLog(
            dealer_id=dealer.id,
            job_id=job_id,
            scraping_type=ScrapingType.INVENTORY_LIST,
            status=ScrapingStatus.PENDING,
            target_make=make,
            target_model=model,
            created_at=datetime.now(timezone.utc),
        )
        session.add(scraping_log)
        session.commit()

        service = ScrapingService(session)
        result = await service.scrape_dealer(
            dealer_id=dealer.id,
            job_id=job_id,
            scraping_type=ScrapingType.INVENTORY_LIST,
            target_make=make,
            target_model=model,
        )

        session.refresh(scraping_log)

        tokens_used = 0
        if isinstance(result, dict):
            tokens_used = result.get("tokens_total") or result.get("tokens_used") or 0

        return {
            "dealer_id": dealer.id,
            "dealer_code": dealer.code,
            "dealer_name": dealer.name,
            "status": scraping_log.status.value,
            "vehicles_found": scraping_log.vehicles_found or 0,
            "vehicles_added": scraping_log.vehicles_added or 0,
            "vehicles_updated": scraping_log.vehicles_updated or 0,
            "prices_updated": scraping_log.prices_updated or 0,
            "tokens_used": tokens_used,
            "target_url": scraping_log.target_url,
            "error": scraping_log.error_message,
        }
    except Exception as exc:  # pragma: no cover - diagnostic output
        session.rollback()
        return {
            "dealer_id": dealer_id,
            "dealer_code": None,
            "dealer_name": None,
            "status": "error",
            "error": str(exc),
        }
    finally:
        session.close()


async def scrape_batch(dealers: Sequence[Tuple[int, str, str]], make: str, model: str) -> List[dict]:
    results: List[dict] = []
    for dealer_id, dealer_code, dealer_name in dealers:
        print(f"\nScraping {dealer_name} ({dealer_code})...")
        info = await scrape_single(dealer_id, make, model)
        tokens = info.get("tokens_used") or 0
        print(
            f"  Status: {info.get('status')} | Vehicles found: {info.get('vehicles_found')} "
            f"| Added: {info.get('vehicles_added')} | Updated: {info.get('vehicles_updated')} "
            f"| Tokens: {tokens}"
        )
        if info.get("error"):
            print(f"  Error: {info['error']}")
        results.append(info)
    return results


def main() -> None:
    args = parse_args()
    skip_codes = [code.strip() for code in args.skip.split(",") if code.strip()]
    dealer_infos = load_dealer_infos(args.limit, args.offset, skip_codes)
    if not dealer_infos:
        print("No dealers matched the requested filters.")
        return

    results = asyncio.run(scrape_batch(dealer_infos, args.make, args.model))

    total_tokens = sum((res.get("tokens_used") or 0) for res in results)
    success_count = sum(1 for res in results if res.get("status") == "success")
    print("\n=== Batch Summary ===")
    print(f"Dealers processed: {len(results)}")
    print(f"Successful scrapes: {success_count}")
    print(f"Total Firecrawl tokens used: {total_tokens}")


if __name__ == "__main__":
    main()
