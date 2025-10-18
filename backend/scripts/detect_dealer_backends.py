#!/usr/bin/env python
"""
Script to detect dealer backend types from markdown files and update database.
"""

import sys
import os
from pathlib import Path
from typing import Dict, List, Tuple
import json
from collections import Counter

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

from app.models import Dealer
from app.services.url_patterns import (
    detect_backend_type,
    generate_inventory_url,
    extract_inventory_urls_from_markdown,
    DealerBackendType
)

# Load environment variables
load_dotenv()

# Database connection
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vehicle_admin:vehicle_password@localhost:5432/vehicle_inventory")
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)

# Markdown files directory
MARKDOWN_DIR = Path("/Users/mark/vehicle-inventory-system/dealer_markdowns")


def analyze_dealer_markdown(dealer: Dealer) -> Dict:
    """
    Analyze a dealer's markdown file to detect backend type.

    Args:
        dealer: Dealer object from database

    Returns:
        Dictionary with analysis results
    """
    # Try to find markdown file for this dealer
    domain = dealer.homepage_url.replace("https://", "").replace("http://", "")

    # Try different file naming patterns
    possible_files = [
        MARKDOWN_DIR / f"{domain}_.md",
        MARKDOWN_DIR / f"{domain}.md",
        MARKDOWN_DIR / f"www.{domain}_.md",
        MARKDOWN_DIR / f"www.{domain}.md",
    ]

    markdown_file = None
    for file_path in possible_files:
        if file_path.exists():
            markdown_file = file_path
            break

    if not markdown_file:
        # Try to find by dealer name
        for file in MARKDOWN_DIR.glob("*.md"):
            if dealer.name.lower().replace(" ", "") in file.stem.lower():
                markdown_file = file
                break

    if not markdown_file:
        return {
            "dealer_id": dealer.id,
            "dealer_name": dealer.name,
            "homepage_url": dealer.homepage_url,
            "markdown_found": False,
            "backend_type": None,
            "confidence": 0.0,
        }

    # Read and analyze markdown
    try:
        with open(markdown_file, 'r', encoding='utf-8') as f:
            content = f.read()

        backend_type, metadata = detect_backend_type(content, dealer.homepage_url)

        # Extract inventory URLs
        inventory_urls = extract_inventory_urls_from_markdown(content)[:10]  # Limit to 10

        # Generate example URLs for Land Cruiser
        generated_urls = generate_inventory_url(
            dealer.homepage_url,
            backend_type,
            "Land Cruiser",
            "new",
            dealer.code
        )

        return {
            "dealer_id": dealer.id,
            "dealer_name": dealer.name,
            "dealer_code": dealer.code,
            "homepage_url": dealer.homepage_url,
            "markdown_found": True,
            "markdown_file": str(markdown_file),
            "backend_type": backend_type.value,
            "confidence": metadata.get("confidence", 0.0),
            "indicators": metadata.get("indicators", []),
            "sample_inventory_urls": inventory_urls,
            "generated_land_cruiser_urls": generated_urls,
        }

    except Exception as e:
        print(f"Error analyzing {markdown_file}: {e}")
        return {
            "dealer_id": dealer.id,
            "dealer_name": dealer.name,
            "homepage_url": dealer.homepage_url,
            "markdown_found": True,
            "markdown_file": str(markdown_file),
            "error": str(e),
            "backend_type": None,
            "confidence": 0.0,
        }


def update_dealer_backend(dealer_id: int, backend_type: str, config: Dict, db):
    """Update dealer with backend type and URL configuration."""
    dealer = db.query(Dealer).filter(Dealer.id == dealer_id).first()

    if dealer:
        dealer.backend_type = backend_type

        # Update scraping config
        existing_config = dealer.scraping_config or {}
        existing_config.update(config)
        dealer.scraping_config = existing_config

        # Set URL templates based on backend type
        if backend_type == DealerBackendType.CDK_GLOBAL.value:
            dealer.inventory_url_template = "/new-inventory/index.htm?make=Toyota&model={model}"
            dealer.vehicle_url_template = "/new-inventory/index.htm?vin={vin}"
        elif backend_type == DealerBackendType.DEALER_INSPIRE.value:
            dealer.inventory_url_template = "/new-vehicles/{model_slug}/"
            dealer.vehicle_url_template = "/new-vehicles/inventory/{vin}/"
        elif backend_type == DealerBackendType.DEALER_SOCKET.value:
            dealer.inventory_url_template = "/searchnew.aspx?model={model}"
            dealer.vehicle_url_template = "/vehicledetails.aspx?vin={vin}"
        elif backend_type == DealerBackendType.FOX_DEALER.value:
            dealer.inventory_url_template = "/inventory/new-toyota-{model_underscore}/"
            dealer.vehicle_url_template = "/inventory/vin/{vin}/"

        db.commit()
        return True
    return False


def main():
    """Main execution function."""
    print("=" * 70)
    print("Dealer Backend Detection and Classification")
    print("=" * 70)

    db = SessionLocal()

    try:
        # Get all dealers
        dealers = db.query(Dealer).all()
        print(f"\nAnalyzing {len(dealers)} dealers...")

        results = []
        backend_counts = Counter()
        high_confidence_updates = []

        # Analyze each dealer
        for i, dealer in enumerate(dealers, 1):
            if i % 50 == 0:
                print(f"  Processed {i}/{len(dealers)} dealers...")

            analysis = analyze_dealer_markdown(dealer)
            results.append(analysis)

            if analysis["backend_type"]:
                backend_counts[analysis["backend_type"]] += 1

                # If high confidence, prepare for update
                if analysis["confidence"] >= 0.5:
                    high_confidence_updates.append(analysis)

        # Print summary
        print("\n" + "=" * 70)
        print("ANALYSIS SUMMARY")
        print("=" * 70)

        print("\nBackend Type Distribution:")
        for backend_type, count in backend_counts.most_common():
            percentage = (count / len(dealers)) * 100
            print(f"  {backend_type:<20} {count:>4} dealers ({percentage:.1f}%)")

        print(f"\nMarkdown Files Found: {sum(1 for r in results if r['markdown_found'])}/{len(results)}")
        print(f"High Confidence Detections (>50%): {len(high_confidence_updates)}")

        # Show sample results for each backend type
        print("\n" + "=" * 70)
        print("SAMPLE DETECTIONS BY BACKEND TYPE")
        print("=" * 70)

        for backend_type in DealerBackendType:
            if backend_type == DealerBackendType.UNKNOWN:
                continue

            type_results = [r for r in results if r.get("backend_type") == backend_type.value][:3]

            if type_results:
                print(f"\n{backend_type.value}:")
                for r in type_results:
                    print(f"  - {r['dealer_name']} (Code: {r['dealer_code']})")
                    print(f"    URL: {r['homepage_url']}")
                    print(f"    Confidence: {r.get('confidence', 0):.2f}")
                    if r.get('generated_land_cruiser_urls'):
                        print(f"    Generated URL: {r['generated_land_cruiser_urls'][0]}")

        # Ask if user wants to update database
        print("\n" + "=" * 70)
        response = input(f"\nUpdate database with {len(high_confidence_updates)} high-confidence detections? (y/N): ")

        if response.lower() == 'y':
            updated_count = 0
            for update in high_confidence_updates:
                config = {
                    "detection_confidence": update["confidence"],
                    "detection_indicators": update.get("indicators", []),
                    "sample_urls": update.get("sample_inventory_urls", [])[:5],
                }

                if update_dealer_backend(
                    update["dealer_id"],
                    update["backend_type"],
                    config,
                    db
                ):
                    updated_count += 1

            print(f"✓ Updated {updated_count} dealers with backend information")

        # Save detailed results to file
        output_file = Path("backend_detection_results.json")
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)

        print(f"\n✓ Detailed results saved to {output_file}")

        # Show some stats about unknown backends
        unknown_dealers = [r for r in results if not r.get("backend_type") or r["backend_type"] == "UNKNOWN"]
        if unknown_dealers:
            print(f"\n⚠ {len(unknown_dealers)} dealers with unknown backend:")
            for r in unknown_dealers[:10]:
                print(f"  - {r['dealer_name']}: {r['homepage_url']}")

    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

    print("\n" + "=" * 70)
    print("Analysis Complete!")
    print("=" * 70)


if __name__ == "__main__":
    main()