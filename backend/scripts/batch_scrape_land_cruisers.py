#!/usr/bin/env python3
"""
Batch scrape all 466 dealers for Land Cruiser inventory.
This script coordinates the scraping process and tracks progress.
"""

import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List

sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal


class BatchScrapeCoordinator:
    """Coordinate batch scraping of all dealers."""

    def __init__(self):
        self.db = SessionLocal()
        self.stats = {
            'total_dealers': 0,
            'dealers_processed': 0,
            'dealers_with_inventory': 0,
            'land_cruisers_found': 0,
            'new_vins': 0,
            'new_inventory_entries': 0,
            'prices_updated': 0,
            'scrape_errors': [],
            'parse_errors': [],
            'started_at': datetime.now()
        }
        self.progress_file = Path(__file__).parent / 'scrape_progress.json'
        self.results_file = Path(__file__).parent / 'scrape_results.json'

    def load_dealers(self) -> List[Dict]:
        """Load dealer list from JSON."""
        dealers_file = Path(__file__).parent / 'land_cruiser_scrape_urls.json'
        with open(dealers_file) as f:
            dealers = json.load(f)
        self.stats['total_dealers'] = len(dealers)
        return dealers

    def load_progress(self) -> Dict:
        """Load progress from previous run if exists."""
        if self.progress_file.exists():
            with open(self.progress_file) as f:
                return json.load(f)
        return {'completed_dealer_ids': [], 'failed_dealer_ids': []}

    def save_progress(self, progress: Dict):
        """Save progress to file."""
        with open(self.progress_file, 'w') as f:
            json.dump(progress, f, indent=2)

    def save_dealer_markdown(self, dealer_info: Dict, markdown: str):
        """Save dealer markdown to file for reference."""
        output_dir = Path(__file__).parent.parent / 'dealer_markdowns'
        output_dir.mkdir(exist_ok=True)

        filename = f"{dealer_info['dealer_code']}_{dealer_info['backend_type']}_land_cruiser.md"
        filepath = output_dir / filename

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"# {dealer_info['dealer_name']}\n")
            f.write(f"Dealer Code: {dealer_info['dealer_code']}\n")
            f.write(f"Backend: {dealer_info['backend_type']}\n")
            f.write(f"URL: {dealer_info['url']}\n")
            f.write(f"Scraped: {datetime.now().isoformat()}\n")
            f.write(f"\n---\n\n")
            f.write(markdown)

    def process_dealer_result(self, dealer_info: Dict, markdown: str) -> Dict:
        """Process scraped markdown for a dealer."""
        from scripts.process_scraped_dealers import process_dealer_scrape

        try:
            result = process_dealer_scrape(dealer_info, markdown, self.db)

            # Update stats
            self.stats['dealers_processed'] += 1
            if result['land_cruisers_found'] > 0:
                self.stats['dealers_with_inventory'] += 1
            self.stats['land_cruisers_found'] += result['land_cruisers_found']
            self.stats['new_vins'] += result['new_vins']
            self.stats['new_inventory_entries'] += result['new_inventory']
            self.stats['prices_updated'] += result['prices_updated']

            # Save markdown for reference
            self.save_dealer_markdown(dealer_info, markdown)

            return {
                'success': True,
                'dealer_name': dealer_info['dealer_name'],
                'dealer_code': dealer_info['dealer_code'],
                'backend_type': dealer_info['backend_type'],
                'land_cruisers': result['land_cruisers_found'],
                'new_vins': result['new_vins'],
                'new_inventory': result['new_inventory'],
                'prices_updated': result['prices_updated']
            }

        except Exception as e:
            error_msg = f"{dealer_info['dealer_name']}: {str(e)}"
            self.stats['parse_errors'].append(error_msg)
            return {
                'success': False,
                'dealer_name': dealer_info['dealer_name'],
                'error': str(e)
            }

    def print_stats(self):
        """Print current statistics."""
        elapsed = (datetime.now() - self.stats['started_at']).total_seconds()
        print(f"\n{'=' * 80}")
        print(f"📊 BATCH SCRAPING PROGRESS")
        print(f"{'=' * 80}")
        print(f"Progress: {self.stats['dealers_processed']}/{self.stats['total_dealers']} dealers")
        print(f"Elapsed time: {elapsed/60:.1f} minutes")
        if self.stats['dealers_processed'] > 0:
            rate = self.stats['dealers_processed'] / (elapsed / 60)
            remaining = (self.stats['total_dealers'] - self.stats['dealers_processed']) / rate if rate > 0 else 0
            print(f"Rate: {rate:.1f} dealers/minute")
            print(f"Estimated time remaining: {remaining:.1f} minutes")

        print(f"\n📈 Results:")
        print(f"  Dealers with Land Cruisers: {self.stats['dealers_with_inventory']}")
        print(f"  Total Land Cruisers found: {self.stats['land_cruisers_found']}")
        print(f"  New VINs added: {self.stats['new_vins']}")
        print(f"  New inventory entries: {self.stats['new_inventory_entries']}")
        print(f"  Prices updated: {self.stats['prices_updated']}")

        if self.stats['scrape_errors']:
            print(f"\n⚠️  Scrape errors: {len(self.stats['scrape_errors'])}")
            for error in self.stats['scrape_errors'][:5]:
                print(f"  - {error}")
            if len(self.stats['scrape_errors']) > 5:
                print(f"  ... and {len(self.stats['scrape_errors']) - 5} more")

        if self.stats['parse_errors']:
            print(f"\n⚠️  Parse errors: {len(self.stats['parse_errors'])}")
            for error in self.stats['parse_errors'][:5]:
                print(f"  - {error}")
            if len(self.stats['parse_errors']) > 5:
                print(f"  ... and {len(self.stats['parse_errors']) - 5} more")

    def save_final_results(self):
        """Save final results to JSON."""
        results = {
            'completed_at': datetime.now().isoformat(),
            'duration_minutes': (datetime.now() - self.stats['started_at']).total_seconds() / 60,
            'stats': {
                'total_dealers': self.stats['total_dealers'],
                'dealers_processed': self.stats['dealers_processed'],
                'dealers_with_inventory': self.stats['dealers_with_inventory'],
                'land_cruisers_found': self.stats['land_cruisers_found'],
                'new_vins': self.stats['new_vins'],
                'new_inventory_entries': self.stats['new_inventory_entries'],
                'prices_updated': self.stats['prices_updated'],
                'scrape_errors': len(self.stats['scrape_errors']),
                'parse_errors': len(self.stats['parse_errors'])
            },
            'errors': {
                'scrape_errors': self.stats['scrape_errors'],
                'parse_errors': self.stats['parse_errors']
            }
        }

        with open(self.results_file, 'w') as f:
            json.dump(results, f, indent=2)

        print(f"\n📄 Results saved to: {self.results_file}")

    def get_dealers_to_scrape(self, dealers: List[Dict], progress: Dict) -> List[Dict]:
        """Filter dealers that need to be scraped."""
        completed_ids = set(progress.get('completed_dealer_ids', []))
        failed_ids = set(progress.get('failed_dealer_ids', []))

        # Return dealers not yet completed
        return [d for d in dealers if d['dealer_id'] not in completed_ids]

    def generate_scraping_instructions(self):
        """Generate instructions for MCP-based scraping."""
        dealers = self.load_dealers()
        progress = self.load_progress()
        to_scrape = self.get_dealers_to_scrape(dealers, progress)

        print(f"\n{'=' * 80}")
        print(f"🚗 LAND CRUISER BATCH SCRAPING - MCP INTEGRATION")
        print(f"{'=' * 80}")
        print(f"\nTotal dealers: {len(dealers)}")
        print(f"Already completed: {len(progress.get('completed_dealer_ids', []))}")
        print(f"Remaining to scrape: {len(to_scrape)}")

        print(f"\n💡 SCRAPING STRATEGY:")
        print(f"  1. Use Firecrawl MCP to scrape each dealer URL")
        print(f"  2. Process markdown using process_dealer_scrape()")
        print(f"  3. Track progress and handle errors")
        print(f"  4. Save results incrementally")

        print(f"\n📋 NEXT STEPS:")
        print(f"  This script will output dealer URLs to be scraped.")
        print(f"  Claude Code will use Firecrawl MCP to scrape them.")
        print(f"  Results will be processed and saved to the database.")

        # Group by backend for reporting
        by_backend = {}
        for dealer in to_scrape:
            backend = dealer['backend_type']
            if backend not in by_backend:
                by_backend[backend] = []
            by_backend[backend].append(dealer)

        print(f"\n📊 Remaining dealers by backend:")
        for backend, dealer_list in sorted(by_backend.items(), key=lambda x: -len(x[1])):
            print(f"  {backend:20} {len(dealer_list):3} dealers")

        return to_scrape

    def close(self):
        """Close database connection."""
        self.db.close()


def main():
    """Main entry point."""
    coordinator = BatchScrapeCoordinator()

    try:
        # Generate scraping instructions
        dealers_to_scrape = coordinator.generate_scraping_instructions()

        print(f"\n{'=' * 80}")
        print(f"🎯 Ready to begin batch scraping!")
        print(f"{'=' * 80}")
        print(f"\nThe scraping process will be coordinated by Claude Code using Firecrawl MCP.")
        print(f"\nDealers to scrape: {len(dealers_to_scrape)}")

        # Save the list of dealers to scrape for the next step
        scrape_list_file = Path(__file__).parent / 'dealers_to_scrape.json'
        with open(scrape_list_file, 'w') as f:
            json.dump(dealers_to_scrape, f, indent=2)

        print(f"📄 Saved dealer list to: {scrape_list_file}")

    finally:
        coordinator.close()


if __name__ == "__main__":
    main()
