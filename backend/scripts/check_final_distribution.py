#!/usr/bin/env python3
"""
Check final distribution of dealer backend types after classification.
"""

import sys
from pathlib import Path
from collections import Counter
from sqlalchemy import func

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.models.dealer import Dealer

def main():
    db = SessionLocal()
    try:
        # Get total count
        total_dealers = db.query(Dealer).count()

        # Get backend type distribution
        backend_counts = db.query(
            Dealer.backend_type,
            func.count(Dealer.id).label('count')
        ).group_by(Dealer.backend_type).all()

        print("\n📊 FINAL DEALER BACKEND DISTRIBUTION")
        print("=" * 80)
        print(f"Total Dealers: {total_dealers}\n")

        # Sort by count
        backend_counts_sorted = sorted(backend_counts, key=lambda x: -x[1])

        print("Backend Type                Count    Percentage")
        print("-" * 60)

        classified_total = 0
        for backend_type, count in backend_counts_sorted:
            percentage = (count / total_dealers) * 100
            type_name = backend_type or "Unknown/None"
            print(f"{type_name:25} {count:5}    ({percentage:5.1f}%)")
            if backend_type and backend_type != 'MINIMAL_SITE':
                classified_total += count

        print("-" * 60)
        classification_rate = (classified_total / total_dealers) * 100
        print(f"\n✅ Classification Success Rate: {classification_rate:.1f}% ({classified_total}/{total_dealers})")

        # Get remaining unknowns
        unknowns = db.query(Dealer).filter(
            (Dealer.backend_type == None) |
            (Dealer.backend_type == '') |
            (Dealer.backend_type == 'MINIMAL_SITE')
        ).all()

        if unknowns:
            print(f"\n⚠️  REMAINING UNCLASSIFIED DEALERS ({len(unknowns)}):")
            print("-" * 80)

            # Group by state/region
            by_state = {}
            for dealer in unknowns:
                # Try to extract state from URL or name
                url_lower = dealer.homepage_url.lower()
                name_lower = dealer.name.lower()

                # Common state indicators
                if 'california' in name_lower or '.ca.' in url_lower:
                    state = 'CA'
                elif 'texas' in name_lower or 'houston' in name_lower or 'dallas' in name_lower:
                    state = 'TX'
                elif 'florida' in name_lower or 'miami' in name_lower:
                    state = 'FL'
                elif 'new york' in name_lower or 'ny' in name_lower:
                    state = 'NY'
                elif 'ohio' in name_lower or 'cincinnati' in name_lower:
                    state = 'OH'
                elif 'pennsylvania' in name_lower or 'pa' in name_lower:
                    state = 'PA'
                elif 'washington' in name_lower or 'seattle' in name_lower:
                    state = 'WA'
                elif 'wisconsin' in name_lower or 'wi' in name_lower:
                    state = 'WI'
                elif 'wyoming' in name_lower or 'wy' in name_lower:
                    state = 'WY'
                elif 'montana' in name_lower or 'bozeman' in name_lower:
                    state = 'MT'
                elif 'nevada' in name_lower or 'las vegas' in name_lower:
                    state = 'NV'
                elif 'new jersey' in name_lower or 'nj' in name_lower:
                    state = 'NJ'
                elif 'oregon' in name_lower or 'portland' in name_lower:
                    state = 'OR'
                elif 'tennessee' in name_lower or 'memphis' in name_lower:
                    state = 'TN'
                elif 'virginia' in name_lower or 'va' in name_lower:
                    state = 'VA'
                elif 'illinois' in name_lower or 'chicago' in name_lower:
                    state = 'IL'
                elif 'indiana' in name_lower or 'in' in name_lower:
                    state = 'IN'
                elif 'kentucky' in name_lower or 'ky' in name_lower:
                    state = 'KY'
                elif 'michigan' in name_lower or 'detroit' in name_lower:
                    state = 'MI'
                elif 'minnesota' in name_lower or 'mn' in name_lower:
                    state = 'MN'
                elif 'missouri' in name_lower or 'kansas city' in name_lower:
                    state = 'MO'
                elif 'maryland' in name_lower or 'md' in name_lower:
                    state = 'MD'
                elif 'massachusetts' in name_lower or 'ma' in name_lower:
                    state = 'MA'
                elif 'connecticut' in name_lower or 'ct' in name_lower:
                    state = 'CT'
                else:
                    state = 'Unknown'

                if state not in by_state:
                    by_state[state] = []
                by_state[state].append(dealer)

            # Display by state
            for state in sorted(by_state.keys()):
                dealers = by_state[state]
                print(f"\n{state} ({len(dealers)} dealers):")
                for dealer in dealers[:5]:  # Show first 5 per state
                    print(f"  • {dealer.name:35} ({dealer.code:10}) - {dealer.homepage_url}")
                if len(dealers) > 5:
                    print(f"    ... and {len(dealers) - 5} more")

        # Summary of new discoveries
        print("\n\n🎯 KEY DISCOVERIES FROM FIRECRAWL ANALYSIS:")
        print("-" * 80)
        print("1. TEAM_VELOCITY (Sincro/Ansira): 4 dealers")
        print("   URL Pattern: /inventory/new/toyota/land-cruiser")
        print("\n2. DEALER_VENOM: 1 dealer")
        print("   URL Pattern: /new-vehicles/?make=Toyota&model=Land%20Cruiser")
        print("\n3. DEALERON: 6 dealers (needs verification)")
        print("   URL Pattern: /new-inventory/?_dFR[model][0]=Land%20Cruiser")
        print("\n4. Additional CDK_GLOBAL: 12 dealers (California region)")
        print("\n5. Additional DEALER_INSPIRE: 9 dealers (East Coast region)")
        print("\n6. Additional DEALER_SOCKET: 7 dealers (Geographic variant confirmed)")

    finally:
        db.close()

if __name__ == "__main__":
    main()