#!/usr/bin/env python
"""
Re-analyze dealers with unknown backend types using updated detection.
"""

import sys
import os
from pathlib import Path
from collections import Counter
import json

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine, or_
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


def analyze_dealer_markdown(dealer: Dealer):
    """Analyze a dealer's markdown file with updated detection."""

    # Try to find markdown file
    domain = dealer.homepage_url.replace("https://", "").replace("http://", "")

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
        # Try without www
        domain_no_www = domain.replace("www.", "")
        for file_path in [
            MARKDOWN_DIR / f"{domain_no_www}_.md",
            MARKDOWN_DIR / f"{domain_no_www}.md",
        ]:
            if file_path.exists():
                markdown_file = file_path
                break

    if not markdown_file:
        return {
            "dealer_id": dealer.id,
            "dealer_name": dealer.name,
            "homepage_url": dealer.homepage_url,
            "markdown_found": False,
            "backend_type": None,
        }

    # Read and analyze markdown
    try:
        with open(markdown_file, 'r', encoding='utf-8') as f:
            content = f.read()

        backend_type, metadata = detect_backend_type(content, dealer.homepage_url)

        # Extract sample URLs
        inventory_urls = extract_inventory_urls_from_markdown(content)

        # Look for specific Land Cruiser URL
        land_cruiser_url = None
        for url in inventory_urls:
            if 'land-cruiser' in url.lower() or 'land_cruiser' in url.lower():
                land_cruiser_url = url
                break

        return {
            "dealer_id": dealer.id,
            "dealer_name": dealer.name,
            "dealer_code": dealer.code,
            "homepage_url": dealer.homepage_url,
            "markdown_found": True,
            "markdown_file": str(markdown_file.name),
            "backend_type": backend_type.value,
            "confidence": metadata.get("confidence", 0.0),
            "indicators": metadata.get("indicators", []),
            "variant": metadata.get("variant", ""),
            "land_cruiser_url": land_cruiser_url,
            "sample_urls": inventory_urls[:5] if inventory_urls else [],
        }

    except Exception as e:
        print(f"Error analyzing {markdown_file}: {e}")
        return {
            "dealer_id": dealer.id,
            "dealer_name": dealer.name,
            "homepage_url": dealer.homepage_url,
            "markdown_found": True,
            "error": str(e),
            "backend_type": None,
        }


def main():
    """Main execution function."""
    print("=" * 70)
    print("Re-analyzing Unknown Dealers with Updated Detection")
    print("=" * 70)

    db = SessionLocal()

    try:
        # Get all unknown dealers
        unknown_dealers = db.query(Dealer).filter(
            or_(
                Dealer.backend_type == "UNKNOWN",
                Dealer.backend_type.is_(None)
            )
        ).all()

        print(f"\nFound {len(unknown_dealers)} dealers with unknown backend")
        print("Re-analyzing with updated detection logic...")

        results = []
        newly_detected = []
        still_unknown = []

        # Analyze each dealer
        for i, dealer in enumerate(unknown_dealers, 1):
            if i % 10 == 0:
                print(f"  Processed {i}/{len(unknown_dealers)} dealers...")

            analysis = analyze_dealer_markdown(dealer)
            results.append(analysis)

            if analysis["backend_type"] and analysis["backend_type"] != "UNKNOWN":
                if analysis["confidence"] >= 0.5:
                    newly_detected.append(analysis)
            else:
                still_unknown.append(analysis)

        # Print results
        print("\n" + "=" * 70)
        print("RE-ANALYSIS RESULTS")
        print("=" * 70)

        print(f"\nTotal Unknown Dealers: {len(unknown_dealers)}")
        print(f"Newly Detected: {len(newly_detected)}")
        print(f"Still Unknown: {len(still_unknown)}")

        # Show breakdown by backend type
        backend_counts = Counter(r["backend_type"] for r in newly_detected)

        if backend_counts:
            print("\nNewly Detected Backend Types:")
            for backend_type, count in backend_counts.most_common():
                percentage = (count / len(newly_detected)) * 100
                print(f"  {backend_type:<20} {count:>3} ({percentage:.1f}%)")

        # Show DealerSocket geographic variants
        geographic_dealers = [d for d in newly_detected
                             if d.get("variant") == "geographic" or
                             "Geographic Pattern" in str(d.get("indicators", []))]

        if geographic_dealers:
            print(f"\nDealerSocket Geographic Variants Found: {len(geographic_dealers)}")
            for dealer in geographic_dealers[:5]:
                print(f"  - {dealer['dealer_name']} ({dealer['dealer_code']})")
                if dealer.get('land_cruiser_url'):
                    print(f"    Land Cruiser URL: {dealer['land_cruiser_url']}")

        # Still unknown
        if still_unknown:
            print(f"\nStill Unknown ({len(still_unknown)} dealers):")
            for dealer in still_unknown[:10]:
                print(f"  - {dealer['dealer_name']}: {dealer['homepage_url']}")
                if not dealer['markdown_found']:
                    print(f"    (No markdown file found)")

        # Ask to update database
        if newly_detected:
            print("\n" + "=" * 70)
            response = input(f"\nUpdate database with {len(newly_detected)} newly detected backends? (y/N): ")

            if response.lower() == 'y':
                updated_count = 0

                for dealer_data in newly_detected:
                    dealer = db.query(Dealer).filter(
                        Dealer.id == dealer_data["dealer_id"]
                    ).first()

                    if dealer:
                        dealer.backend_type = dealer_data["backend_type"]

                        # Update scraping config
                        config = dealer.scraping_config or {}
                        config.update({
                            "detection_confidence": dealer_data["confidence"],
                            "detection_indicators": dealer_data.get("indicators", []),
                            "detection_variant": dealer_data.get("variant", ""),
                            "sample_urls": dealer_data.get("sample_urls", []),
                        })

                        if dealer_data.get('land_cruiser_url'):
                            config["land_cruiser_url"] = dealer_data["land_cruiser_url"]

                        dealer.scraping_config = config

                        # Set URL templates based on variant
                        if dealer_data["backend_type"] == "DEALER_SOCKET":
                            if dealer_data.get("variant") == "geographic":
                                # Extract city and state from sample URL if available
                                if dealer_data.get('land_cruiser_url'):
                                    import re
                                    match = re.search(r'/search/new-toyota-land-cruiser-([\w-]+)-([a-z]{2})/',
                                                    dealer_data['land_cruiser_url'])
                                    if match:
                                        city, state = match.groups()
                                        dealer.inventory_url_template = f"/search/new-toyota-{{model_slug}}-{city}-{state}/?cy={{city_code}}&md={{model_id}}&tp=new"
                                    else:
                                        dealer.inventory_url_template = "/search/new-toyota-{model_slug}-{city}-{state}/?cy={city_code}&md={model_id}&tp=new"
                                else:
                                    dealer.inventory_url_template = "/search/new-toyota-{model_slug}-{city}-{state}/?cy={city_code}&md={model_id}&tp=new"
                            else:
                                dealer.inventory_url_template = "/searchnew.aspx?model={model}"

                        updated_count += 1

                db.commit()
                print(f"✓ Updated {updated_count} dealers with backend information")

        # Save results
        output_file = Path("reanalysis_results.json")
        with open(output_file, 'w') as f:
            json.dump({
                "newly_detected": newly_detected,
                "still_unknown": still_unknown,
                "summary": {
                    "total_unknown": len(unknown_dealers),
                    "newly_detected": len(newly_detected),
                    "still_unknown": len(still_unknown),
                    "backend_breakdown": dict(backend_counts)
                }
            }, f, indent=2, default=str)

        print(f"\n✓ Results saved to {output_file}")

    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
        import traceback
        traceback.print_exc()
    finally:
        db.close()

    print("\n" + "=" * 70)
    print("Re-analysis Complete!")
    print("=" * 70)


if __name__ == "__main__":
    main()