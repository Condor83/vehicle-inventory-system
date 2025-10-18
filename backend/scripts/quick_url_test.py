#!/usr/bin/env python
"""Quick test of URL generation for a few dealers."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
import os

from app.models import Dealer
from app.services.url_patterns import generate_inventory_url, DealerBackendType

# Load environment variables
load_dotenv()

# Database connection
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vehicle_admin:vehicle_password@localhost:5432/vehicle_inventory")
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


def main():
    """Test URL generation for sample dealers."""
    print("=" * 70)
    print("Quick URL Generation Test")
    print("=" * 70)

    db = SessionLocal()

    try:
        # Test one dealer from each major backend type
        test_cases = [
            ("CDK_GLOBAL", 4),      # ROGERS TOYOTA
            ("DEALER_INSPIRE", 5),   # PARKER TOYOTA
            ("DEALER_SOCKET", 1),    # PETERSON TOYOTA
            ("FOX_DEALER", 121),     # FINDLAY TOYOTA PRESCOTT
            ("DEALER_ALCHEMY", 2),   # STONES TOWN & COUNTRY TOY
        ]

        for backend_type_str, dealer_id in test_cases:
            dealer = db.query(Dealer).filter(Dealer.id == dealer_id).first()

            if not dealer:
                print(f"\n✗ Dealer ID {dealer_id} not found")
                continue

            print(f"\n{backend_type_str} - {dealer.name}")
            print(f"  Homepage: {dealer.homepage_url}")
            print(f"  Stored Backend: {dealer.backend_type}")

            # Generate URLs for Land Cruiser
            backend_type = DealerBackendType[backend_type_str]
            urls = generate_inventory_url(
                dealer.homepage_url,
                backend_type,
                "Land Cruiser",
                "new",
                dealer.code
            )

            print(f"  Generated URLs:")
            for url in urls[:3]:  # Show first 3
                print(f"    - {url}")

            # Also show stored template if available
            if dealer.inventory_url_template:
                print(f"  Stored Template: {dealer.inventory_url_template}")

    except Exception as e:
        print(f"Error: {e}")
    finally:
        db.close()

    print("\n" + "=" * 70)
    print("URLs ready for scraping!")
    print("=" * 70)


if __name__ == "__main__":
    main()