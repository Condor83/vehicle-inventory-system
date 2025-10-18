#!/usr/bin/env python3
"""
Analyze unknown dealers to identify patterns and potential backend types.
"""

import os
import sys
import re
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.models.dealer import Dealer

def extract_urls_from_markdown(markdown_content):
    """Extract all URLs from markdown content."""
    # Pattern to find all URLs
    url_pattern = r'https?://[^\s\)"\]><]+'
    urls = re.findall(url_pattern, markdown_content)

    # Filter out common non-inventory URLs
    inventory_keywords = [
        'inventory', 'vehicle', 'new', 'search',
        'model', 'toyota', 'land-cruiser', 'landcruiser',
        'vdp', 'detail', 'stock', 'vin'
    ]

    relevant_urls = []
    for url in urls:
        url_lower = url.lower()
        if any(keyword in url_lower for keyword in inventory_keywords):
            relevant_urls.append(url)

    return relevant_urls

def analyze_dealer_markdown(dealer, markdown_dir):
    """Analyze a dealer's markdown file for patterns."""
    # Find matching markdown file
    markdown_files = list(Path(markdown_dir).glob(f"*{dealer.code}*.md"))

    if not markdown_files:
        # Try alternative search patterns
        name_parts = dealer.name.lower().replace(' ', '-')
        markdown_files = list(Path(markdown_dir).glob(f"*{name_parts}*.md"))

    if not markdown_files:
        return {
            'dealer': dealer,
            'markdown_found': False,
            'urls': [],
            'patterns': []
        }

    # Read the first matching file
    markdown_file = markdown_files[0]
    with open(markdown_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # Extract URLs
    urls = extract_urls_from_markdown(content)

    # Look for specific patterns
    patterns = []

    # Check for DealerOn
    if re.search(r'dealeron\.com|powered by dealeron|dealeron', content.lower()):
        patterns.append('POSSIBLE_DEALERON')

    # Check for AutoRevo
    if re.search(r'autorevo\.com|powered by autorevo|autorevo', content.lower()):
        patterns.append('POSSIBLE_AUTOREVO')

    # Check for DealerFire
    if re.search(r'dealerfire\.com|powered by dealerfire|dealerfire', content.lower()):
        patterns.append('POSSIBLE_DEALERFIRE')

    # Check for Sincro/Ansira
    if re.search(r'sincro|ansira|team velocity', content.lower()):
        patterns.append('POSSIBLE_SINCRO')

    # Check for specific URL patterns
    if any('/vehicles/' in url for url in urls):
        patterns.append('URL_PATTERN_/vehicles/')
    if any('/inventory/' in url for url in urls):
        patterns.append('URL_PATTERN_/inventory/')
    if any('VehicleSearchResults' in url for url in urls):
        patterns.append('URL_PATTERN_VehicleSearchResults')
    if any('/new-cars/' in url for url in urls):
        patterns.append('URL_PATTERN_/new-cars/')
    if any('/toyota/' in url for url in urls):
        patterns.append('URL_PATTERN_/toyota/')

    return {
        'dealer': dealer,
        'markdown_found': True,
        'markdown_file': str(markdown_file),
        'urls': urls[:5],  # First 5 relevant URLs
        'patterns': patterns
    }

def main():
    # Get all unknown dealers (backend_type is None or null)
    db = SessionLocal()
    try:
        unknown_dealers = db.query(Dealer).filter(
            (Dealer.backend_type == None) |
            (Dealer.backend_type == 'Unknown') |
            (Dealer.backend_type == '')
        ).all()

        print(f"\n📊 UNKNOWN DEALERS ANALYSIS")
        print("=" * 80)
        print(f"Total Unknown Dealers: {len(unknown_dealers)}\n")

        # Get markdown directory
        markdown_dir = Path(__file__).parent.parent.parent / "dealer_markdowns"

        if not markdown_dir.exists():
            print(f"❌ Markdown directory not found: {markdown_dir}")
            return

        # Analyze each dealer
        results = []
        for dealer in unknown_dealers:
            result = analyze_dealer_markdown(dealer, markdown_dir)
            results.append(result)

        # Group by patterns found
        pattern_groups = {}
        no_markdown = []
        no_patterns = []

        for result in results:
            if not result['markdown_found']:
                no_markdown.append(result['dealer'])
            elif not result['patterns']:
                no_patterns.append(result)
            else:
                for pattern in result['patterns']:
                    if pattern not in pattern_groups:
                        pattern_groups[pattern] = []
                    pattern_groups[pattern].append(result)

        # Display results
        print("🔍 PATTERN ANALYSIS")
        print("-" * 80)

        for pattern, dealers in sorted(pattern_groups.items(), key=lambda x: -len(x[1])):
            print(f"\n{pattern}: {len(dealers)} dealers")
            print("-" * 40)
            for result in dealers[:3]:  # Show first 3 examples
                print(f"  • {result['dealer'].name} ({result['dealer'].code})")
                print(f"    URL: {result['dealer'].homepage_url}")
                if result['urls']:
                    print(f"    Sample inventory URL: {result['urls'][0]}")

        print("\n\n📋 DETAILED UNKNOWN DEALER LIST")
        print("-" * 80)

        for i, result in enumerate(results, 1):
            dealer = result['dealer']
            print(f"\n{i}. {dealer.name}")
            print(f"   Code: {dealer.code}")
            print(f"   URL: {dealer.homepage_url}")

            if result['markdown_found']:
                print(f"   Patterns: {', '.join(result['patterns']) if result['patterns'] else 'None detected'}")
                if result['urls']:
                    print(f"   Sample URLs:")
                    for url in result['urls'][:2]:
                        print(f"     - {url}")
            else:
                print(f"   ⚠️  No markdown file found")

        # Summary statistics
        print("\n\n📊 SUMMARY STATISTICS")
        print("-" * 80)
        print(f"Total Unknown: {len(unknown_dealers)}")
        print(f"With Markdown: {len(unknown_dealers) - len(no_markdown)}")
        print(f"Without Markdown: {len(no_markdown)}")
        print(f"With Patterns: {sum(1 for r in results if r['patterns'])}")
        print(f"Without Patterns: {len(no_patterns)}")

        if no_markdown:
            print(f"\n⚠️  Dealers without markdown files ({len(no_markdown)}):")
            for dealer in no_markdown[:10]:
                print(f"  • {dealer.name} ({dealer.code})")

    finally:
        db.close()

if __name__ == "__main__":
    main()