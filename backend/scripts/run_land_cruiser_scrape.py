#!/usr/bin/env python3
"""
Execute Land Cruiser inventory scraping using Firecrawl MCP.
This script integrates with Claude Code's MCP server to scrape all 466 dealers.
"""

import sys
import re
import json
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from sqlalchemy import func
from app.core.database import SessionLocal
from app.models.dealer import Dealer
from app.models.vehicle import Vehicle

class LandCruiserMCPScraper:
    """Scrape Land Cruiser inventory using Firecrawl MCP integration."""

    # Land Cruiser URL patterns by backend type
    LAND_CRUISER_PATTERNS = {
        'CDK_GLOBAL': '{homepage}/new-inventory/index.htm?make=Toyota&model=Land%20Cruiser',
        'DEALER_SOCKET': '{homepage}/search/new-toyota-land-cruiser',
        'DEALER_INSPIRE': '{homepage}/new-vehicles/toyota/land-cruiser/',
        'DEALERON': '{homepage}/new-vehicles/toyota/land-cruiser/',
        'TEAM_VELOCITY': '{homepage}/inventory/new/toyota/land-cruiser',
        'FOX_DEALER': '{homepage}/new-inventory?make=Toyota&model=Land%20Cruiser',
        'DEALER_VENOM': '{homepage}/new-vehicles/?make=Toyota&model=Land%20Cruiser',
        'DEALER_ALCHEMY': '{homepage}/new-inventory/toyota/land-cruiser',
        'SMARTPATH': '{homepage}/inventory/search?dealerCd={dealer_code}&series=landcruiser&type=new',
    }

    def __init__(self):
        self.db = SessionLocal()
        self.stats = {
            'dealers_processed': 0,
            'dealers_with_inventory': 0,
            'land_cruisers_found': 0,
            'new_vins_added': 0,
            'prices_updated': 0,
            'errors': [],
            'scrape_failures': []
        }

    def build_land_cruiser_url(self, dealer: Dealer) -> str:
        """Build Land Cruiser-specific inventory URL for a dealer."""
        backend = dealer.backend_type
        homepage = dealer.homepage_url.rstrip('/')

        if backend not in self.LAND_CRUISER_PATTERNS:
            # Fallback to generic pattern
            return f"{homepage}/new-inventory/?make=Toyota&model=Land%20Cruiser"

        pattern = self.LAND_CRUISER_PATTERNS[backend]
        return pattern.format(homepage=homepage, dealer_code=dealer.code or '')

    def parse_land_cruiser_inventory(self, markdown: str, dealer: Dealer) -> List[Dict]:
        """Parse Land Cruiser vehicles from inventory page markdown."""
        vehicles = []

        # Toyota VIN prefixes (Land Cruisers typically JTE or JTD)
        TOYOTA_VIN_PREFIXES = ['JTE', 'JTD', '4T1', '5YF', '7MU']

        # Find all potential VINs (17 characters)
        vin_pattern = r'\b([A-HJ-NPR-Z0-9]{17})\b'
        potential_vins = re.findall(vin_pattern, markdown)

        # Filter for Toyota VINs
        toyota_vins = [vin for vin in potential_vins
                      if any(vin.startswith(prefix) for prefix in TOYOTA_VIN_PREFIXES)]

        # For each VIN, try to extract surrounding vehicle data
        for vin in toyota_vins:
            # Find context around VIN (800 chars before and after for better context)
            vin_position = markdown.find(vin)
            if vin_position == -1:
                continue

            start = max(0, vin_position - 800)
            end = min(len(markdown), vin_position + 800)
            context = markdown[start:end]

            # Check if this is a Land Cruiser
            if not re.search(r'Land\s*Cruiser', context, re.IGNORECASE):
                continue  # Skip non-Land Cruiser vehicles

            vehicle = {
                'vin': vin,
                'dealer_id': dealer.id,
                'dealer_code': dealer.code
            }

            # Extract year (2024-2026 expected for new Land Cruisers)
            year_match = re.search(r'(202[4-6])', context)
            if year_match:
                vehicle['year'] = int(year_match.group(1))

            # Extract pricing based on backend type
            vehicle.update(self.extract_pricing(context, dealer.backend_type))

            # Extract trim level
            trim_match = re.search(r'Land\s*Cruiser\s+([A-Z0-9]+|1958|Base)', context, re.IGNORECASE)
            if trim_match:
                vehicle['trim'] = trim_match.group(1)

            # Extract colors
            ext_color_match = re.search(r'(?:Ext(?:erior)?|Color)[:\s]*([A-Za-z\s]+)', context)
            if ext_color_match:
                vehicle['exterior_color'] = ext_color_match.group(1).strip()

            int_color_match = re.search(r'(?:Int(?:erior)?)[:\s]*([A-Za-z\s]+)', context)
            if int_color_match:
                vehicle['interior_color'] = int_color_match.group(1).strip()

            # Extract stock number
            stock_match = re.search(r'Stock\s*#?[:\s]*([A-Z0-9]+)', context, re.IGNORECASE)
            if stock_match:
                vehicle['stock'] = stock_match.group(1)

            # Extract status
            status_match = re.search(r'(In Stock|In Transit|In Production|On Order|Available)', context, re.IGNORECASE)
            if status_match:
                vehicle['status'] = status_match.group(1)

            # Only add if we have minimum required data (VIN and some price)
            if 'vin' in vehicle and any(key in vehicle for key in ['msrp', 'total_price', 'tsrp', 'total_srp']):
                vehicles.append(vehicle)

        return vehicles

    def extract_pricing(self, context: str, backend_type: str) -> Dict:
        """Extract pricing based on backend type patterns."""
        pricing = {}

        # Common price patterns
        price_patterns = [
            (r'Total SRP[:\s]*\$?([\d,]+)', 'total_srp'),
            (r'TSRP[:\s]*\$?([\d,]+)', 'tsrp'),
            (r'MSRP[:\s]*\$?([\d,]+)', 'msrp'),
            (r'Internet Price[:\s]*\$?([\d,]+)', 'internet_price'),
            (r'Sale Price[:\s]*\$?([\d,]+)', 'sale_price'),
            (r'Advertised Price[:\s]*\$?([\d,]+)', 'advertised_price'),
            (r'Smart Price[:\s]*\$?([\d,]+)', 'smart_price'),
            (r'Vehicle Selling Price[:\s]*\$?([\d,]+)', 'selling_price'),
        ]

        # Try each pattern
        for pattern, price_type in price_patterns:
            match = re.search(pattern, context, re.IGNORECASE)
            if match:
                try:
                    price = int(match.group(1).replace(',', ''))
                    # Sanity check - Land Cruisers are $55k-$90k range
                    if 50000 <= price <= 100000:
                        pricing[price_type] = price
                        # Set total_price to the first valid price found
                        if 'total_price' not in pricing:
                            pricing['total_price'] = price
                except ValueError:
                    continue

        # Check for dealer discount
        discount_match = re.search(r'Dealer (?:Savings|Discount|Adjustment)[:\s]*-?\$?([\d,]+)', context, re.IGNORECASE)
        if discount_match:
            try:
                pricing['dealer_discount'] = int(discount_match.group(1).replace(',', ''))
            except ValueError:
                pass

        return pricing

    def upsert_vehicle(self, vehicle_data: Dict) -> Tuple[bool, bool]:
        """
        Upsert vehicle to database.
        Returns: (is_new_vin, price_updated)
        """
        try:
            # Check if VIN exists
            existing = self.db.query(Vehicle).filter(
                Vehicle.vin == vehicle_data['vin']
            ).first()

            if existing:
                # Update existing vehicle
                is_new = False
                price_updated = False

                # Update pricing if changed
                if 'total_price' in vehicle_data:
                    new_price = Decimal(str(vehicle_data['total_price']))
                    if existing.current_price != new_price:
                        existing.previous_price = existing.current_price
                        existing.current_price = new_price
                        existing.price_last_updated = datetime.now()
                        price_updated = True

                # Update other fields
                if 'msrp' in vehicle_data:
                    existing.msrp = Decimal(str(vehicle_data['msrp']))
                if 'dealer_discount' in vehicle_data:
                    existing.dealer_discount = Decimal(str(vehicle_data['dealer_discount']))
                if 'status' in vehicle_data:
                    existing.status = vehicle_data['status']

                existing.last_seen_at = datetime.now()

            else:
                # Create new vehicle
                is_new = True
                price_updated = False

                new_vehicle = Vehicle(
                    vin=vehicle_data['vin'],
                    dealer_id=vehicle_data['dealer_id'],
                    year=vehicle_data.get('year', 2025),
                    make='Toyota',
                    model='Land Cruiser',
                    trim=vehicle_data.get('trim'),
                    exterior_color=vehicle_data.get('exterior_color'),
                    interior_color=vehicle_data.get('interior_color'),
                    current_price=Decimal(str(vehicle_data.get('total_price', 0))),
                    msrp=Decimal(str(vehicle_data.get('msrp', 0))),
                    dealer_discount=Decimal(str(vehicle_data.get('dealer_discount', 0))),
                    status=vehicle_data.get('status', 'In Stock'),
                    first_seen_at=datetime.now(),
                    last_seen_at=datetime.now(),
                    price_last_updated=datetime.now()
                )
                self.db.add(new_vehicle)

            self.db.commit()
            return is_new, price_updated

        except Exception as e:
            self.db.rollback()
            print(f"  ❌ Error upserting VIN {vehicle_data['vin']}: {str(e)}")
            self.stats['errors'].append(f"Upsert error for {vehicle_data['vin']}: {str(e)}")
            return False, False

    def save_scrape_result(self, dealer: Dealer, url: str, markdown: str):
        """Save the scraped markdown for debugging/reference."""
        output_dir = Path(__file__).parent.parent / 'dealer_markdowns'
        output_dir.mkdir(exist_ok=True)

        filename = f"{dealer.code}_{dealer.backend_type}_land_cruiser.md"
        filepath = output_dir / filename

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"# {dealer.name}\n")
            f.write(f"Backend: {dealer.backend_type}\n")
            f.write(f"URL: {url}\n")
            f.write(f"Scraped: {datetime.now().isoformat()}\n")
            f.write(f"\n---\n\n")
            f.write(markdown)

    def print_stats(self):
        """Print scraping statistics."""
        print("\n" + "=" * 80)
        print("📊 LAND CRUISER SCRAPING RESULTS")
        print("=" * 80)
        print(f"Dealers processed: {self.stats['dealers_processed']}")
        print(f"Dealers with Land Cruiser inventory: {self.stats['dealers_with_inventory']}")
        print(f"Total Land Cruisers found: {self.stats['land_cruisers_found']}")
        print(f"New VINs added: {self.stats['new_vins_added']}")
        print(f"Prices updated: {self.stats['prices_updated']}")
        print(f"Scrape failures: {len(self.stats['scrape_failures'])}")

        if self.stats['scrape_failures']:
            print(f"\n⚠️  Failed dealers ({len(self.stats['scrape_failures'])}):")
            for failure in self.stats['scrape_failures'][:10]:
                print(f"  - {failure}")
            if len(self.stats['scrape_failures']) > 10:
                print(f"  ... and {len(self.stats['scrape_failures']) - 10} more")

        if self.stats['errors']:
            print(f"\n⚠️  Errors encountered: {len(self.stats['errors'])}")
            for error in self.stats['errors'][:5]:
                print(f"  - {error}")
            if len(self.stats['errors']) > 5:
                print(f"  ... and {len(self.stats['errors']) - 5} more")

        print(f"\n💰 Estimated Cost:")
        print(f"  Scrape operations: {self.stats['dealers_processed']} × $0.0005 = ${self.stats['dealers_processed'] * 0.0005:.2f}")


def main():
    """Main entry point for MCP-integrated scraping."""
    print("\n" + "=" * 80)
    print("🚗 LAND CRUISER INVENTORY SCRAPER (MCP Integration)")
    print("=" * 80)

    scraper = LandCruiserMCPScraper()

    # Get all dealers with URLs
    dealers = scraper.db.query(Dealer).filter(
        Dealer.homepage_url != None,
        Dealer.homepage_url != ''
    ).all()

    print(f"\n📊 Found {len(dealers)} dealers to process")

    # Group by backend for reporting
    by_backend = {}
    for dealer in dealers:
        backend = dealer.backend_type or 'Unknown'
        if backend not in by_backend:
            by_backend[backend] = []
        by_backend[backend].append(dealer)

    print("\nDealer distribution:")
    for backend, dealer_list in sorted(by_backend.items(), key=lambda x: -len(x[1])):
        print(f"  {backend:20} {len(dealer_list):3} dealers")

    print(f"\n🔄 Starting scrape process...")
    print(f"Note: This script outputs URLs for MCP scraping via Claude Code")
    print(f"Each URL will be scraped by Firecrawl MCP server\n")

    # Output dealer information for MCP scraping
    # This will be picked up by the MCP integration in Claude Code
    dealers_to_scrape = []
    for dealer in dealers:
        url = scraper.build_land_cruiser_url(dealer)
        dealers_to_scrape.append({
            'dealer_id': dealer.id,
            'dealer_name': dealer.name,
            'dealer_code': dealer.code,
            'backend_type': dealer.backend_type,
            'url': url
        })

    # Save the list for processing
    output_file = Path(__file__).parent / 'land_cruiser_scrape_urls.json'
    with open(output_file, 'w') as f:
        json.dump(dealers_to_scrape, f, indent=2)

    print(f"✅ Generated {len(dealers_to_scrape)} URLs for scraping")
    print(f"📄 Saved to: {output_file}")
    print(f"\n💡 Next: Use Firecrawl MCP to scrape these URLs and parse results")

    scraper.db.close()
    return dealers_to_scrape


if __name__ == "__main__":
    dealers_to_scrape = main()
