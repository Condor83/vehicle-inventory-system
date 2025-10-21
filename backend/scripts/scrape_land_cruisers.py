#!/usr/bin/env python3
"""
Scrape Land Cruiser inventory from all 466 dealers.
Focus only on Land Cruiser models, upsert pricing and add new VINs.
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
from app.models.vehicle import Vehicle  # Assuming this model exists

class LandCruiserScraper:
    """Scrape Land Cruiser inventory across all dealers."""

    # Land Cruiser URL patterns by backend type
    LAND_CRUISER_PATTERNS = {
        'CDK_GLOBAL': {
            'pattern': '{homepage}/new-inventory/index.htm?make=Toyota&model=Land%20Cruiser',
            'alternate': '{homepage}/new-inventory/index.htm?model=Land+Cruiser'
        },
        'DEALER_SOCKET': {
            # Note: Some DealerSocket sites use /search/ instead of /searchnew.aspx
            'pattern': '{homepage}/search/new-toyota-land-cruiser',
            'alternate': '{homepage}/searchnew.aspx?ModelAndTrim=Land%20Cruiser',
            'fallback': '{homepage}/search/new-toyota-land-cruiser-{city}-{state}/?cy={zip}&md=306&mk=63&tp=new'
        },
        'DEALER_INSPIRE': {
            'pattern': '{homepage}/new-vehicles/toyota/land-cruiser/',
            'alternate': '{homepage}/new-toyota-land-cruiser/'
        },
        'DEALERON': {
            'pattern': '{homepage}/new-vehicles/toyota/land-cruiser/',
            'alternate': '{homepage}/inventory/new/toyota/land-cruiser'
        },
        'TEAM_VELOCITY': {
            'pattern': '{homepage}/inventory/new/toyota/land-cruiser',
            'alternate': '{homepage}/new-inventory/toyota-land-cruiser'
        },
        'FOX_DEALER': {
            'pattern': '{homepage}/new-inventory?make=Toyota&model=Land%20Cruiser',
            'alternate': None
        },
        'DEALER_VENOM': {
            'pattern': '{homepage}/new-vehicles/?make=Toyota&model=Land%20Cruiser',
            'alternate': None
        },
        'DEALER_ALCHEMY': {
            'pattern': '{homepage}/new-inventory/toyota/land-cruiser',
            'alternate': None
        },
        'SMARTPATH': {
            'pattern': 'https://smartpath.{domain}/inventory/search?dealerCd={dealer_code}&series=landcruiser&type=new',
            'alternate': None
        }
    }

    def __init__(self):
        self.db = SessionLocal()
        self.stats = {
            'dealers_processed': 0,
            'land_cruisers_found': 0,
            'new_vins_added': 0,
            'prices_updated': 0,
            'errors': []
        }

    def build_land_cruiser_url(self, dealer: Dealer) -> str:
        """Build Land Cruiser-specific inventory URL for a dealer."""
        backend = dealer.backend_type
        homepage = dealer.homepage_url.rstrip('/')

        if backend not in self.LAND_CRUISER_PATTERNS:
            # Fallback to generic pattern
            return f"{homepage}/new-inventory/?make=Toyota&model=Land%20Cruiser"

        pattern = self.LAND_CRUISER_PATTERNS[backend]['pattern']

        # Special handling for SmartPath
        if backend == 'SMARTPATH':
            domain = homepage.replace('https://', '').replace('http://', '').replace('www.', '')
            return pattern.format(domain=domain, dealer_code=dealer.code)

        return pattern.format(homepage=homepage)

    def parse_land_cruiser_inventory(self, markdown: str, dealer: Dealer) -> List[Dict]:
        """Parse Land Cruiser vehicles from inventory page markdown."""
        vehicles = []

        # Toyota VIN prefixes
        TOYOTA_VIN_PREFIXES = ['JTE', 'JTD', '4T1', '5YF', '7MU']

        # Find all potential VINs (17 characters)
        vin_pattern = r'\b([A-HJ-NPR-Z0-9]{17})\b'
        potential_vins = re.findall(vin_pattern, markdown)

        # Filter for Toyota VINs
        toyota_vins = [vin for vin in potential_vins
                      if any(vin.startswith(prefix) for prefix in TOYOTA_VIN_PREFIXES)]

        # For each VIN, try to extract surrounding vehicle data
        for vin in toyota_vins:
            # Find context around VIN (500 chars before and after)
            vin_position = markdown.find(vin)
            if vin_position == -1:
                continue

            start = max(0, vin_position - 500)
            end = min(len(markdown), vin_position + 500)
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
            trim_match = re.search(r'Land\s*Cruiser\s+([A-Z0-9]+|1958)', context, re.IGNORECASE)
            if trim_match:
                vehicle['trim'] = trim_match.group(1)

            # Extract colors
            ext_color_match = re.search(r'(?:Ext(?:erior)?|Color)[:\s]*([A-Za-z\s]+)', context)
            if ext_color_match:
                vehicle['exterior_color'] = ext_color_match.group(1).strip()

            int_color_match = re.search(r'(?:Int(?:erior)?)[:\s]*([A-Za-z\s]+)', context)
            if int_color_match:
                vehicle['interior_color'] = int_color_match.group(1).strip()

            # Extract status
            status_match = re.search(r'(In Stock|In Transit|In Production|On Order)', context, re.IGNORECASE)
            if status_match:
                vehicle['status'] = status_match.group(1)

            # Only add if we have minimum required data
            if 'vin' in vehicle and ('msrp' in vehicle or 'total_price' in vehicle):
                vehicles.append(vehicle)
                print(f"  ✓ Found Land Cruiser: VIN {vin[-8:]}, Price: ${vehicle.get('total_price', vehicle.get('msrp', 'N/A'))}")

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
        discount_match = re.search(r'Dealer (?:Savings|Discount|Adjustment)[:\s]*-?\$?([\d,]+)', context)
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
            return False, False

    def scrape_dealer(self, dealer: Dealer) -> Dict:
        """
        Scrape Land Cruiser inventory for a single dealer.
        NOTE: This is a placeholder - actual Firecrawl MCP call would go here.
        """
        print(f"\n🔍 Scraping {dealer.name} ({dealer.backend_type})")

        # Build Land Cruiser URL
        url = self.build_land_cruiser_url(dealer)
        print(f"  URL: {url}")

        # TODO: Replace with actual Firecrawl MCP call
        # For now, return sample data structure
        return {
            'success': False,
            'message': 'Firecrawl MCP integration needed',
            'url': url
        }

    def run_bulk_scrape(self):
        """Run bulk Land Cruiser scraping for all dealers."""
        print("\n" + "=" * 80)
        print("🚗 LAND CRUISER INVENTORY SCRAPER")
        print("=" * 80)

        # Get all dealers
        dealers = self.db.query(Dealer).filter(
            Dealer.homepage_url != None
        ).all()

        print(f"\n📊 Processing {len(dealers)} dealers...")

        # Group by backend type for reporting
        by_backend = {}
        for dealer in dealers:
            backend = dealer.backend_type or 'Unknown'
            if backend not in by_backend:
                by_backend[backend] = []
            by_backend[backend].append(dealer)

        print("\nDealer distribution:")
        for backend, dealer_list in sorted(by_backend.items(), key=lambda x: -len(x[1])):
            print(f"  {backend:20} {len(dealer_list):3} dealers")

        # Process each dealer
        for i, dealer in enumerate(dealers, 1):
            print(f"\n[{i}/{len(dealers)}] Processing {dealer.name}...")

            # Build URL and show it
            url = self.build_land_cruiser_url(dealer)
            print(f"  URL: {url}")

            # TODO: Add actual Firecrawl scraping here
            # result = await firecrawl_scrape(url)
            # vehicles = self.parse_land_cruiser_inventory(result['markdown'], dealer)

            self.stats['dealers_processed'] += 1

        # Print final statistics
        self.print_stats()

    def print_stats(self):
        """Print scraping statistics."""
        print("\n" + "=" * 80)
        print("📊 SCRAPING COMPLETE")
        print("=" * 80)
        print(f"Dealers processed: {self.stats['dealers_processed']}")
        print(f"Land Cruisers found: {self.stats['land_cruisers_found']}")
        print(f"New VINs added: {self.stats['new_vins_added']}")
        print(f"Prices updated: {self.stats['prices_updated']}")

        if self.stats['errors']:
            print(f"\n⚠️  Errors encountered: {len(self.stats['errors'])}")
            for error in self.stats['errors'][:5]:
                print(f"  - {error}")

def main():
    """Main entry point."""
    scraper = LandCruiserScraper()

    # Show sample URLs for each backend type
    print("\n🔧 SAMPLE LAND CRUISER URLs BY BACKEND:")
    print("-" * 60)

    db = SessionLocal()
    for backend in ['CDK_GLOBAL', 'DEALER_SOCKET', 'DEALER_INSPIRE', 'DEALERON']:
        dealer = db.query(Dealer).filter(Dealer.backend_type == backend).first()
        if dealer:
            url = scraper.build_land_cruiser_url(dealer)
            print(f"\n{backend}:")
            print(f"  Dealer: {dealer.name}")
            print(f"  URL: {url}")
    db.close()

    print("\n" + "=" * 80)
    print("Ready to scrape Land Cruiser inventory!")
    print("\nThis script will:")
    print("1. Build Land Cruiser-specific URLs for each dealer")
    print("2. Scrape inventory pages with Firecrawl")
    print("3. Extract VINs and pricing for Land Cruisers only")
    print("4. Upsert data to the database")
    print("\nNote: Firecrawl MCP integration needed for actual scraping")

    # Uncomment to run the actual scrape
    # scraper.run_bulk_scrape()

if __name__ == "__main__":
    main()