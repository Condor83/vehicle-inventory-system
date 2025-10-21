#!/usr/bin/env python3
"""
Run a single dealer scraping job end-to-end for manual validation.

This script triggers the enhanced scraping service for a specific dealer/model
combination and prints summary statistics once complete.
"""

import argparse
import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4

# Ensure backend package is importable when running as a script.
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

from app.core.database import SessionLocal  # noqa:E402
from app.models import Dealer, ScrapingLog, ScrapingStatus, ScrapingType  # noqa:E402
from app.services.scraping import ScrapingService  # noqa:E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a single dealer scrape.")
    parser.add_argument("--dealer-code", required=True, help="Dealer code (e.g. 11035)")
    parser.add_argument(
        "--model",
        default="Land Cruiser",
        help="Target model name for inventory scraping (default: Land Cruiser)",
    )
    parser.add_argument(
        "--make",
        default="Toyota",
        help="Target make name for inventory scraping (default: Toyota)",
    )
    return parser.parse_args()


async def run_scrape(dealer_code: str, make: str, model: str) -> None:
    db = SessionLocal()

    try:
        dealer: Optional[Dealer] = (
            db.query(Dealer).filter(Dealer.code == dealer_code).first()
        )
        if not dealer:
            raise SystemExit(f"Dealer with code {dealer_code} not found.")

        job_id = f"manual_{uuid4()}"
        scraping_log = ScrapingLog(
            dealer_id=dealer.id,
            job_id=job_id,
            scraping_type=ScrapingType.INVENTORY_LIST,
            status=ScrapingStatus.PENDING,
            target_make=make,
            target_model=model,
            created_at=datetime.now(timezone.utc),
        )
        db.add(scraping_log)
        db.commit()

        service = ScrapingService(db)
        await service.scrape_dealer(
            dealer_id=dealer.id,
            job_id=job_id,
            scraping_type=ScrapingType.INVENTORY_LIST,
            target_make=make,
            target_model=model,
        )

        db.refresh(scraping_log)

        print(f"Dealer: {dealer.name} ({dealer.code})")
        print(f"Status: {scraping_log.status.value}")
        print(f"Vehicles found: {scraping_log.vehicles_found or 0}")
        print(f"Vehicles added: {scraping_log.vehicles_added or 0}")
        print(f"Vehicles updated: {scraping_log.vehicles_updated or 0}")
        print(f"Prices updated: {scraping_log.prices_updated or 0}")
        if scraping_log.error_message:
            print(f"Error: {scraping_log.error_message}")

    finally:
        db.close()


def main() -> None:
    args = parse_args()
    asyncio.run(run_scrape(args.dealer_code, args.make, args.model))


if __name__ == "__main__":
    main()
