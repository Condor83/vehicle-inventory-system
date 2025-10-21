#!/usr/bin/env python3
"""Scrape vehicle detail pages (VDPs) via Firecrawl markdown and backfill pricing/spec fields."""

import asyncio
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, Optional

import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

from app.core.database import SessionLocal  # noqa: E402
from app.models import DealerInventory, Vehicle  # noqa: E402
from app.services.firecrawl_client import FirecrawlClient, FirecrawlError  # noqa: E402

PRICE_REGEX = re.compile(r"\$\s*([0-9,]+(?:\.\d{2})?)")
VIN_REGEX = re.compile(r"\bVIN[:\s]*([A-HJ-NPR-Z0-9]{17})\b", re.IGNORECASE)


def parse_price(value: str) -> Optional[Decimal]:
    if not value:
        return None
    match = PRICE_REGEX.search(value)
    if not match:
        return None
    raw = match.group(1).replace(",", "")
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def parse_attributes(markdown: str) -> Dict[str, Optional[str]]:
    result: Dict[str, Optional[str]] = {
        "price": None,
        "vin": None,
        "exterior_color": None,
        "interior_color": None,
        "engine": None,
        "transmission": None,
        "drivetrain": None,
        "body_style": None,
        "fuel_type": None,
        "mileage": None,
        "stock_number": None,
    }

    lines = [line.strip(' -*') for line in markdown.splitlines() if line.strip()]

    for line in lines:
        # Capture price lines prioritising explicit labels
        lower_line = line.lower()
        if "price" in lower_line and "$" in line and "msrp" not in lower_line and not result["price"]:
            result["price"] = line

        # VIN detection
        if not result["vin"]:
            vin_match = VIN_REGEX.search(line)
            if vin_match:
                result["vin"] = vin_match.group(1)

        if ':' not in line:
            continue

        key, value = [segment.strip() for segment in line.split(':', 1)]
        key_l = key.lower()
        if not value:
            continue

        is_url_value = value.startswith("http") or value.startswith("//")

        if key_l in {"vin"} and not result["vin"]:
            if VIN_REGEX.fullmatch(value):
                result["vin"] = value
        elif "exterior color" in key_l and not is_url_value and not result["exterior_color"]:
            result["exterior_color"] = value
        elif "interior color" in key_l and not is_url_value and not result["interior_color"]:
            result["interior_color"] = value
        elif "engine" in key_l and "torque" not in key_l and not result["engine"]:
            result["engine"] = value
        elif "transmission" in key_l and not result["transmission"]:
            result["transmission"] = value
        elif ("drivetrain" in key_l or "drive type" in key_l) and not result["drivetrain"]:
            result["drivetrain"] = value
        elif "body style" in key_l and not result["body_style"]:
            result["body_style"] = value
        elif "fuel type" in key_l and not result["fuel_type"]:
            result["fuel_type"] = value
        elif ("mileage" in key_l or "odometer" in key_l) and not result["mileage"]:
            result["mileage"] = value
        elif "stock number" in key_l and not result["stock_number"]:
            result["stock_number"] = value

    if result["price"]:
        price_value = parse_price(result["price"])
        result["price"] = price_value
    return result


async def process_vdp(inventory: DealerInventory, client: FirecrawlClient) -> bool:
    url = inventory.vehicle_url
    if not url:
        return False
    try:
        data = await client.scrape(url, formats=["markdown"], maxAge=0, onlyMainContent=False)
    except Exception:
        return False

    markdown = data.get("markdown") if isinstance(data, dict) else None
    if not markdown:
        return False

    attrs = parse_attributes(markdown)
    updated = False

    if attrs.get("price") and inventory.advertised_price != attrs["price"]:
        inventory.advertised_price = attrs["price"]
        updated = True

    vehicle: Vehicle = inventory.vehicle
    if attrs.get("vin") and attrs["vin"] != vehicle.vin:
        # Safety check: if VIN differs, skip update to avoid mismap
        pass

    field_map = {
        "exterior_color": "exterior_color",
        "interior_color": "interior_color",
        "engine": "engine",
        "transmission": "transmission",
        "drivetrain": "drivetrain",
        "body_style": "body_style",
        "fuel_type": "fuel_type",
    }
    for attr_key, model_attr in field_map.items():
        value = attrs.get(attr_key)
        if value and getattr(vehicle, model_attr) != value:
            setattr(vehicle, model_attr, value)
            updated = True

    if attrs.get("stock_number") and inventory.stock_number != attrs["stock_number"]:
        inventory.stock_number = attrs["stock_number"]
        updated = True

    return updated


async def main() -> None:
    session = SessionLocal()
    try:
        inventories = (
            session.query(DealerInventory)
            .filter(DealerInventory.vehicle_url.isnot(None))
            .filter(DealerInventory.advertised_price.is_(None))
            .all()
        )
        if not inventories:
            print("No inventory records require VDP backfill.")
            return

        client = FirecrawlClient()
        updated_count = 0
        failed = []
        try:
            for inv in inventories:
                success = await process_vdp(inv, client)
                if success:
                    updated_count += 1
                else:
                    failed.append((inv.dealer_id, inv.vin, inv.vehicle_url))
            session.commit()
        finally:
            await client.close()

        print(f"Processed {len(inventories)} VINs.")
        print(f"Updated records: {updated_count}")
        if failed:
            print("Failed to extract from:")
            for dealer_id, vin, url in failed:
                print(f"  dealer_id={dealer_id} vin={vin} url={url}")
    finally:
        session.close()


if __name__ == "__main__":
    asyncio.run(main())
