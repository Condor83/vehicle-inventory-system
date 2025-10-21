#!/usr/bin/env python3
"""
Test scraping of a few dealers to verify URLs work.
"""

import sys
from pathlib import Path
import asyncio
import aiohttp

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.models.dealer import Dealer

async def test_dealer_url(dealer, session):
    """Test if a dealer URL returns expected content."""
    try:
        # Build inventory URL based on backend type
        inventory_url = build_inventory_url(dealer)

        async with session.get(inventory_url, timeout=10) as response:
            if response.status == 200:
                content = await response.text()

                # Quick checks for expected content
                checks = {
                    'has_vehicles': any(word in content.lower() for word in ['vehicle', 'inventory', 'toyota']),
                    'has_dealer_name': dealer.name.lower().replace('toyota', '').strip().split()[0].lower() in content.lower(),
                    'has_vin_pattern': 'JTE' in content or 'JTD' in content or '4T1' in content  # Toyota VIN prefixes
                }

                return {
                    'dealer': dealer.name,
                    'backend': dealer.backend_type,
                    'status': response.status,
                    'success': all(checks.values()),
                    'checks': checks,
                    'url': inventory_url
                }
            else:
                return {
                    'dealer': dealer.name,
                    'backend': dealer.backend_type,
                    'status': response.status,
                    'success': False,
                    'error': f'HTTP {response.status}'
                }
    except Exception as e:
        return {
            'dealer': dealer.name,
            'backend': dealer.backend_type,
            'success': False,
            'error': str(e)
        }

def build_inventory_url(dealer):
    """Build inventory URL based on backend type."""
    base_url = dealer.homepage_url.rstrip('/')

    # Common patterns by backend type
    if dealer.backend_type == 'DEALER_SOCKET':
        return f"{base_url}/searchnew.aspx?Type=N&Make=Toyota"
    elif dealer.backend_type == 'CDK_GLOBAL':
        return f"{base_url}/new-inventory/index.htm?make=Toyota"
    elif dealer.backend_type == 'DEALER_INSPIRE':
        return f"{base_url}/new-vehicles/"
    elif dealer.backend_type == 'DEALERON':
        return f"{base_url}/new-vehicles/toyota/"
    elif dealer.backend_type == 'TEAM_VELOCITY':
        return f"{base_url}/inventory/new/toyota/"
    else:
        return f"{base_url}/new-inventory"

async def test_sample_dealers():
    """Test a sample of dealers from each backend type."""
    db = SessionLocal()

    try:
        # Get 2 dealers from each backend type for testing
        backend_types = ['CDK_GLOBAL', 'DEALER_SOCKET', 'DEALER_INSPIRE', 'DEALERON']
        test_dealers = []

        for backend in backend_types:
            dealers = db.query(Dealer).filter(
                Dealer.backend_type == backend
            ).limit(2).all()
            test_dealers.extend(dealers)

        print(f"\n🧪 TESTING {len(test_dealers)} DEALER URLs")
        print("=" * 60)

        # Test all dealers concurrently
        async with aiohttp.ClientSession() as session:
            tasks = [test_dealer_url(dealer, session) for dealer in test_dealers]
            results = await asyncio.gather(*tasks)

        # Analyze results
        successful = 0
        failed = []

        for result in results:
            if result['success']:
                successful += 1
                print(f"✅ {result['dealer']:30} | {result['backend']:15} | OK")
            else:
                failed.append(result)
                error_msg = result.get('error', f"Status {result.get('status', 'Unknown')}")
                print(f"❌ {result['dealer']:30} | {result['backend']:15} | {error_msg}")

        print(f"\n📊 TEST RESULTS:")
        print("-" * 40)
        print(f"Successful: {successful}/{len(test_dealers)} ({successful/len(test_dealers)*100:.1f}%)")

        if failed:
            print(f"\n⚠️  Failed URLs ({len(failed)}):")
            for f in failed:
                print(f"  - {f['dealer']} ({f['backend']})")
                print(f"    URL: {f.get('url', 'N/A')}")
                print(f"    Error: {f.get('error', 'Unknown')}")

        print(f"\n💡 RECOMMENDATIONS:")
        if successful == len(test_dealers):
            print("✅ All test URLs working! Ready for full-scale scraping.")
        elif successful >= len(test_dealers) * 0.8:
            print("✅ Most URLs working. Consider using Firecrawl for the failed ones.")
        else:
            print("⚠️  Many failures. May need to verify URL patterns or use Firecrawl's map function.")

    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(test_sample_dealers())