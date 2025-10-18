#!/usr/bin/env python
"""Show sample of dealers with unknown backend types."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine, or_
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
import os

from app.models import Dealer

# Load environment variables
load_dotenv()

# Database connection
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vehicle_admin:vehicle_password@localhost:5432/vehicle_inventory")
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


def main():
    """Show dealers with unknown backend types."""
    print("=" * 70)
    print("Dealers with Unknown Backend Types - Sample for Manual Review")
    print("=" * 70)

    db = SessionLocal()

    try:
        # Get dealers with unknown or null backend type
        unknown_dealers = db.query(Dealer).filter(
            or_(
                Dealer.backend_type == "UNKNOWN",
                Dealer.backend_type.is_(None)
            )
        ).order_by(Dealer.name).limit(20).all()

        print(f"\nFound {len(unknown_dealers)} unknown dealers in sample")
        print("\nHere are 5 diverse examples for manual inspection:\n")

        # Select 5 diverse samples
        sample_indices = [0, 4, 8, 12, 16] if len(unknown_dealers) >= 17 else range(min(5, len(unknown_dealers)))

        for i, idx in enumerate(sample_indices, 1):
            if idx < len(unknown_dealers):
                dealer = unknown_dealers[idx]
                print(f"{i}. {dealer.name}")
                print(f"   Code: {dealer.code}")
                print(f"   Homepage: {dealer.homepage_url}")
                print(f"   Backend Type: {dealer.backend_type or 'None'}")

                # Try to find markdown file
                domain = dealer.homepage_url.replace("https://", "").replace("http://", "")
                markdown_path = Path(f"/Users/mark/vehicle-inventory-system/dealer_markdowns/{domain}_.md")

                if markdown_path.exists():
                    print(f"   Markdown: ✓ Found ({markdown_path.name})")
                else:
                    print(f"   Markdown: ✗ Not found")

                print()

        # Show full list of unknowns
        print("\n" + "-" * 70)
        print("Full list of dealers with unknown backend (first 20):")
        print("-" * 70)

        for dealer in unknown_dealers:
            print(f"  - {dealer.name:<35} {dealer.homepage_url}")

        # Additional search patterns to check
        print("\n" + "=" * 70)
        print("Suggested manual checks:")
        print("=" * 70)
        print("""
1. View page source and search for:
   - Platform indicators (e.g., "DealerOn", "AutoRevo", "DealerFire")
   - CDN/asset URLs (e.g., "dealeron.com", "autorevo-powersites.com")
   - JavaScript framework hints
   - Form action URLs for inventory search

2. Check inventory/search URLs:
   - Try: /inventory, /new-inventory, /vehicles, /search
   - Look at URL structure when filtering by model
   - Note query parameter patterns

3. Inspect network requests:
   - Filter inventory and watch XHR/Fetch requests
   - Note API endpoint patterns
   - Check response format (JSON, HTML, etc.)

4. Common patterns to look for:
   - DealerOn: Uses "/apis/widget/INVENTORY" endpoints
   - AutoRevo: Has "autorevo-powersites" in assets
   - DealerFire: Uses "dealerfire.com" CDN
   - Dealer.com Mobile: Different from standard CDK
   - Custom WordPress: Look for wp-content paths
        """)

    except Exception as e:
        print(f"Error: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    main()