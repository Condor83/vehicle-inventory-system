#!/usr/bin/env python3
"""
Scrape a sample of unknown dealers to identify backend patterns.
"""

import sys
from pathlib import Path
import time

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.models.dealer import Dealer

def scrape_and_analyze(dealer_url, dealer_name):
    """Scrape a dealer website and analyze for backend patterns."""
    print(f"\nScraping: {dealer_name}")
    print(f"URL: {dealer_url}")
    print("-" * 40)

    # We'll need to call Firecrawl from the main script
    return dealer_url

def main():
    db = SessionLocal()
    try:
        # Get unclassified dealers
        unknown_dealers = db.query(Dealer).filter(
            (Dealer.backend_type == None) |
            (Dealer.backend_type == '')
        ).limit(10).all()  # Start with first 10

        print(f"\n📊 SCRAPING SAMPLE OF UNKNOWN DEALERS")
        print("=" * 80)
        print(f"Analyzing first 10 of {db.query(Dealer).filter((Dealer.backend_type == None) | (Dealer.backend_type == '')).count()} unknown dealers\n")

        # Return list of dealers to scrape
        dealers_to_scrape = []
        for dealer in unknown_dealers:
            dealers_to_scrape.append({
                'name': dealer.name,
                'code': dealer.code,
                'url': dealer.homepage_url
            })

        print("Dealers to scrape:")
        for i, dealer in enumerate(dealers_to_scrape, 1):
            print(f"{i:2}. {dealer['name']:30} | {dealer['url']}")

        return dealers_to_scrape

    finally:
        db.close()

if __name__ == "__main__":
    dealers = main()
    print(f"\n✅ Found {len(dealers) if dealers else 0} dealers to analyze")