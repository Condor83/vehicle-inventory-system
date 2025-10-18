#!/usr/bin/env python3
"""
Check current dealer backend type distribution.
"""

import sys
from pathlib import Path
from collections import Counter

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.models.dealer import Dealer

def main():
    db = SessionLocal()
    try:
        # Get all dealers
        all_dealers = db.query(Dealer).all()

        print(f"\n📊 DEALER BACKEND TYPE DISTRIBUTION")
        print("=" * 80)
        print(f"Total Dealers: {len(all_dealers)}\n")

        # Count backend types
        backend_types = Counter()
        for dealer in all_dealers:
            backend_types[dealer.backend_type or 'None/Null'] += 1

        # Display distribution
        print("Backend Type Distribution:")
        print("-" * 40)
        for backend_type, count in backend_types.most_common():
            percentage = (count / len(all_dealers)) * 100
            print(f"{backend_type:20} {count:4} dealers ({percentage:.1f}%)")

        # Check for None or null backend types
        unclassified = [d for d in all_dealers if not d.backend_type or d.backend_type in ['None', 'null', '']]

        if unclassified:
            print(f"\n\n⚠️  UNCLASSIFIED DEALERS ({len(unclassified)}):")
            print("-" * 80)
            for i, dealer in enumerate(unclassified[:20], 1):  # Show first 20
                print(f"{i:3}. {dealer.name[:40]:40} | Code: {dealer.code:10} | URL: {dealer.homepage_url}")

            if len(unclassified) > 20:
                print(f"\n... and {len(unclassified) - 20} more")

        # Also check for specific values
        print("\n\n📋 CHECKING FOR SPECIFIC VALUES:")
        print("-" * 40)
        print(f"Dealers with 'Unknown': {len([d for d in all_dealers if d.backend_type == 'Unknown'])}")
        print(f"Dealers with None: {len([d for d in all_dealers if d.backend_type is None])}")
        print(f"Dealers with empty string: {len([d for d in all_dealers if d.backend_type == ''])}")

    finally:
        db.close()

if __name__ == "__main__":
    main()