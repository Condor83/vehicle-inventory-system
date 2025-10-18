#!/usr/bin/env python
"""
Test URL generation for different dealer backend types.
"""

import sys
import os
import asyncio
from pathlib import Path
from typing import Dict, List
import json
from collections import defaultdict

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

from app.models import Dealer
from app.services.scraping_enhanced import EnhancedScrapingService
from app.services.url_patterns import DealerBackendType

# Load environment variables
load_dotenv()

# Database connection
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vehicle_admin:vehicle_password@localhost:5432/vehicle_inventory")
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


async def test_dealer_urls(dealer: Dealer, models: List[str], service: EnhancedScrapingService) -> Dict:
    """
    Test URL generation and validation for a dealer.

    Args:
        dealer: Dealer object
        models: List of models to test
        service: Scraping service instance

    Returns:
        Test results dictionary
    """
    results = {
        "dealer_id": dealer.id,
        "dealer_name": dealer.name,
        "dealer_code": dealer.code,
        "homepage": dealer.homepage_url,
        "backend_type": dealer.backend_type,
        "models": {}
    }

    for model in models:
        print(f"    Testing {model}...")

        # Generate URLs
        urls_with_metadata = service.generate_dealer_inventory_urls(dealer, model, "new")

        model_results = {
            "generated_urls": [],
            "best_url": None,
            "tested_count": 0,
        }

        # Test top 3 URLs
        for url, metadata in urls_with_metadata[:3]:
            model_results["generated_urls"].append({
                "url": url,
                "metadata": metadata
            })

            # Test the URL
            test_result = await service.test_inventory_url(url, metadata)
            model_results["tested_count"] += 1

            # Track best URL
            if test_result["success"] and test_result.get("confidence", 0) > 0:
                if not model_results["best_url"] or test_result["confidence"] > model_results["best_url"]["confidence"]:
                    model_results["best_url"] = {
                        "url": url,
                        "confidence": test_result.get("confidence", 0),
                        "indicators": test_result.get("indicators", {})
                    }

        results["models"][model] = model_results

    return results


async def main():
    """Main test execution."""
    print("=" * 70)
    print("URL Generation and Validation Test")
    print("=" * 70)

    db = SessionLocal()
    service = EnhancedScrapingService(db)

    try:
        # Models to test
        test_models = ["Land Cruiser", "4Runner", "Camry", "RAV4"]

        # Get sample dealers from each backend type
        sample_dealers = {}
        for backend_type in DealerBackendType:
            if backend_type == DealerBackendType.UNKNOWN:
                continue

            dealers = db.query(Dealer).filter(
                Dealer.backend_type == backend_type.value
            ).limit(2).all()

            if dealers:
                sample_dealers[backend_type.value] = dealers

        print(f"\nTesting {len(sample_dealers)} backend types with {len(test_models)} models each")
        print(f"Models: {', '.join(test_models)}\n")

        all_results = []

        # Test each backend type
        for backend_type, dealers in sample_dealers.items():
            print(f"\n{backend_type}")
            print("-" * 40)

            for dealer in dealers:
                print(f"  Testing {dealer.name} ({dealer.code})")
                results = await test_dealer_urls(dealer, test_models, service)
                all_results.append(results)

        # Analyze results
        print("\n" + "=" * 70)
        print("RESULTS SUMMARY")
        print("=" * 70)

        # Success rates by backend type
        backend_success = defaultdict(lambda: {"total": 0, "successful": 0})

        for result in all_results:
            backend_type = result["backend_type"]
            for model, model_data in result["models"].items():
                backend_success[backend_type]["total"] += 1
                if model_data.get("best_url"):
                    backend_success[backend_type]["successful"] += 1

        print("\nSuccess Rates by Backend Type:")
        for backend_type, stats in backend_success.items():
            success_rate = (stats["successful"] / stats["total"] * 100) if stats["total"] > 0 else 0
            print(f"  {backend_type:<20} {stats['successful']}/{stats['total']} ({success_rate:.1f}%)")

        # Show sample successful URLs
        print("\n" + "=" * 70)
        print("SAMPLE SUCCESSFUL URLs")
        print("=" * 70)

        for backend_type in sample_dealers.keys():
            print(f"\n{backend_type}:")

            # Find successful examples for this backend
            for result in all_results:
                if result["backend_type"] == backend_type:
                    for model, model_data in result["models"].items():
                        if model_data.get("best_url"):
                            print(f"  {result['dealer_name']} - {model}:")
                            print(f"    URL: {model_data['best_url']['url']}")
                            print(f"    Confidence: {model_data['best_url']['confidence']:.2f}")
                            break
                    break

        # Save detailed results
        output_file = Path("url_generation_test_results.json")
        with open(output_file, 'w') as f:
            json.dump(all_results, f, indent=2, default=str)

        print(f"\n✓ Detailed results saved to {output_file}")

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await service.close()
        db.close()

    print("\n" + "=" * 70)
    print("Test Complete!")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())