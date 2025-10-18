#!/usr/bin/env python3
"""
Crawl remaining unknown dealer websites to discover URL patterns.
"""

import sys
from pathlib import Path
import json

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.models.dealer import Dealer

def get_unknown_dealers():
    """Get list of remaining unknown dealers."""
    db = SessionLocal()
    try:
        # Get unclassified dealers
        unknowns = db.query(Dealer).filter(
            (Dealer.backend_type == None) |
            (Dealer.backend_type == '') |
            (Dealer.backend_type == 'MINIMAL_SITE')
        ).all()

        dealers = []
        for dealer in unknowns:
            dealers.append({
                'id': dealer.id,
                'name': dealer.name,
                'code': dealer.code,
                'url': dealer.homepage_url
            })

        return dealers
    finally:
        db.close()

def main():
    """Main function to coordinate crawling."""
    print("\n🕷️ CRAWLING UNKNOWN DEALER WEBSITES")
    print("=" * 80)

    dealers = get_unknown_dealers()
    print(f"Found {len(dealers)} unknown dealers to crawl\n")

    # We'll process them in batches to avoid overwhelming the system
    # Start with first 5 as a test
    test_batch = dealers[:5]

    print("TEST BATCH (First 5 dealers):")
    print("-" * 40)
    for i, dealer in enumerate(test_batch, 1):
        print(f"{i}. {dealer['name']:30} | {dealer['url']}")

    # Return the dealers for processing
    return test_batch

if __name__ == "__main__":
    dealers = main()

    if dealers:
        print(f"\n✅ Ready to crawl {len(dealers)} dealers")
        print("\nTo crawl these dealers, we'll use Firecrawl's map function")
        print("This will discover all URLs on each site to identify patterns")