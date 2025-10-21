#!/usr/bin/env python3
"""
Check dealer URLs after manual corrections.
"""

import sys
from pathlib import Path
from sqlalchemy import func

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.models.dealer import Dealer

def check_dealer_urls():
    """Analyze dealer URLs after corrections."""
    db = SessionLocal()
    try:
        # Total dealers
        total_dealers = db.query(Dealer).count()
        print(f"\n📊 DEALER URL ANALYSIS")
        print("=" * 60)
        print(f"Total dealers: {total_dealers}")

        # Dealers with homepage URLs
        with_homepage = db.query(Dealer).filter(
            Dealer.homepage_url != None,
            Dealer.homepage_url != ''
        ).count()
        print(f"Dealers with homepage URL: {with_homepage}")

        # Check for URL patterns
        dealers = db.query(Dealer).all()

        # Analyze URL patterns
        url_patterns = {
            'uses_https': 0,
            'has_toyota_in_url': 0,
            'has_dealer_name_in_url': 0,
            'uses_subdomain': 0,
            'smartpath_subdomain': 0
        }

        backend_url_mapping = {}

        for dealer in dealers:
            if dealer.homepage_url:
                url = dealer.homepage_url.lower()

                # Check patterns
                if url.startswith('https://'):
                    url_patterns['uses_https'] += 1

                if 'toyota' in url:
                    url_patterns['has_toyota_in_url'] += 1

                # Check if dealer name is in URL
                name_parts = dealer.name.lower().replace('toyota', '').strip().split()
                if any(part in url for part in name_parts if len(part) > 3):
                    url_patterns['has_dealer_name_in_url'] += 1

                if 'smartpath.' in url:
                    url_patterns['smartpath_subdomain'] += 1
                elif url.count('.') > 2:  # Has subdomain
                    url_patterns['uses_subdomain'] += 1

                # Track backend types
                if dealer.backend_type:
                    if dealer.backend_type not in backend_url_mapping:
                        backend_url_mapping[dealer.backend_type] = []
                    backend_url_mapping[dealer.backend_type].append(dealer.homepage_url)

        print(f"\n📈 URL PATTERNS:")
        print("-" * 40)
        for pattern, count in url_patterns.items():
            percentage = (count / with_homepage * 100) if with_homepage > 0 else 0
            print(f"{pattern:30} {count:4} ({percentage:.1f}%)")

        print(f"\n🔧 BACKEND DISTRIBUTION:")
        print("-" * 40)
        backend_counts = db.query(
            Dealer.backend_type,
            func.count(Dealer.id).label('count')
        ).group_by(Dealer.backend_type).all()

        for backend_type, count in sorted(backend_counts, key=lambda x: -x[1]):
            percentage = (count / total_dealers * 100)
            type_name = backend_type or "Unknown/None"
            print(f"{type_name:25} {count:4} ({percentage:.1f}%)")

        # Check for potential issues
        print(f"\n⚠️  POTENTIAL ISSUES:")
        print("-" * 40)

        # Find dealers without URLs
        no_url = db.query(Dealer).filter(
            (Dealer.homepage_url == None) |
            (Dealer.homepage_url == '')
        ).count()
        if no_url > 0:
            print(f"Dealers without homepage URL: {no_url}")

        # Find dealers with unclassified backend
        unclassified = db.query(Dealer).filter(
            (Dealer.backend_type == None) |
            (Dealer.backend_type == '') |
            (Dealer.backend_type == 'NEEDS_VERIFICATION')
        ).all()

        if unclassified:
            print(f"Dealers needing backend classification: {len(unclassified)}")
            for dealer in unclassified[:5]:
                print(f"  - {dealer.name} ({dealer.code}): {dealer.homepage_url}")
            if len(unclassified) > 5:
                print(f"  ... and {len(unclassified) - 5} more")

        # Sample some URLs to verify they look correct
        print(f"\n🔍 SAMPLE URLs (first 5):")
        print("-" * 60)
        sample_dealers = db.query(Dealer).filter(
            Dealer.homepage_url != None
        ).limit(5).all()

        for dealer in sample_dealers:
            print(f"{dealer.name:30} | {dealer.homepage_url}")

        print(f"\n✅ URL correction complete!")
        print(f"Ready for scraping: {with_homepage}/{total_dealers} dealers have URLs")

    finally:
        db.close()

if __name__ == "__main__":
    check_dealer_urls()