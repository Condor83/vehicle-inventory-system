#!/usr/bin/env python3
"""
Apply homepage/inventory URL corrections from docs/correctedDealerURLs.xlsx.

1. Normalises inventory URLs by replacing hard-coded model strings with the
   placeholders used by the scraping service ({model_slug}, {model_plus}, etc.).
2. Updates the Dealer.homepage_url and Dealer.inventory_url_template columns.
3. Prints a short report listing the updates and any rows that could not be
   templated automatically.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import List, Tuple

import pandas as pd
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))

load_dotenv(Path(__file__).parent.parent / ".env")

from app.core.database import SessionLocal  # noqa: E402
from app.models import Dealer  # noqa: E402

DATA_PATH = Path("docs/correctedDealerURLs.xlsx")

# Predefined substitutions for the most common model encodings.
MODEL_REPLACEMENTS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"land\+cruiser", re.IGNORECASE), "{model_plus}"),
    (re.compile(r"land%20cruiser", re.IGNORECASE), "{model_encoded}"),
    (re.compile(r"land%2bcruiser", re.IGNORECASE), "{model_plus}"),
    (re.compile(r"land\-cruiser", re.IGNORECASE), "{model_slug}"),
    (re.compile(r"landcruiser", re.IGNORECASE), "{model_series}"),
    (re.compile(r"land\s+cruiser", re.IGNORECASE), "{model}"),
    (re.compile(r"4runner", re.IGNORECASE), "{model_slug}"),
    (re.compile(r"tacoma", re.IGNORECASE), "{model_slug}"),
    (re.compile(r"tundra", re.IGNORECASE), "{model_slug}"),
]

# Numeric model identifiers used by several platforms.
ID_REPLACEMENTS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"md=\d+"), "md={model_id}"),
    (re.compile(r"model_code=\d+"), "model_code={model_id}"),
    (re.compile(r"series=landcruiser", re.IGNORECASE), "series={model_series}"),
    (re.compile(r"series=land\-cruiser", re.IGNORECASE), "series={model_slug}"),
    (re.compile(r"dealercd=\d+", re.IGNORECASE), "dealerCd={dealer_code}"),
]


def normalise_inventory_url(raw_url: str) -> Tuple[str, bool]:
    """Replace model-specific tokens with scraping placeholders."""
    if not isinstance(raw_url, str) or not raw_url:
        return raw_url, False

    url = raw_url.strip()

    for pattern, replacement in MODEL_REPLACEMENTS:
        url = pattern.sub(replacement, url)

    for pattern, replacement in ID_REPLACEMENTS:
        url = pattern.sub(replacement, url)

    # Encode leftover spaces with plus to avoid accidental whitespace.
    url = url.replace(" ", "%20")

    success = "{model" in url or "{series" in url or "{model_id}" in url
    return url, success


def main() -> None:
    if not DATA_PATH.exists():
        raise SystemExit(f"Input file not found: {DATA_PATH}")

    df = pd.read_excel(DATA_PATH)

    required_columns = {
        "Dealer Code",
        "Correct Base URL",
        "Correct Inventory List URL",
    }
    if not required_columns.issubset(df.columns):
        missing = required_columns.difference(df.columns)
        raise SystemExit(f"Missing expected columns in spreadsheet: {missing}")

    session = SessionLocal()
    updated = []
    warnings = []

    try:
        for _, row in df.iterrows():
            code = str(row["Dealer Code"]).strip()
            base_url = (row["Correct Base URL"] or "").strip()
            inventory_url = (row["Correct Inventory List URL"] or "").strip()

            if not code:
                continue

            dealer = session.query(Dealer).filter(Dealer.code == code).first()
            if not dealer:
                warnings.append(f"{code}: dealer not found in database")
                continue

            normalised_url, templated = normalise_inventory_url(inventory_url)
            if inventory_url and not templated:
                warnings.append(
                    f"{code} {dealer.name}: inventory URL may require manual templating ({inventory_url})"
                )

            if base_url:
                dealer.homepage_url = base_url
            if normalised_url:
                dealer.inventory_url_template = normalised_url

            updated.append((code, dealer.name, base_url, normalised_url))

        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    print("=== Dealer URL updates ===")
    for code, name, homepage, inventory in updated:
        print(f"{code} {name}\n  homepage -> {homepage}\n  inventory_template -> {inventory}\n")

    if warnings:
        print("=== Warnings ===")
        for message in warnings:
            print(f"- {message}")


if __name__ == "__main__":
    main()
