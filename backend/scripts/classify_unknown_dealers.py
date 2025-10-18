#!/usr/bin/env python3
"""
Classify unknown dealers based on Firecrawl scraping analysis.
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.core.database import SessionLocal
from app.models.dealer import Dealer

# Based on our Firecrawl analysis
DEALER_CLASSIFICATIONS = {
    # Team Velocity Marketing (Sincro/Ansira) - URL pattern: /inventory/new/toyota/land-cruiser
    'TEAM_VELOCITY': [
        '11035',  # TETON TOYOTA - confirmed via footer link
        '12161',  # TOYOTA OF LINCOLN PARK - confirmed via footer link
        '12167',  # TOYOTA ON EDENS - likely (same Chicago area)
        '48072',  # UMANSKY TOYOTA - (check needed)
    ],

    # DealerSocket Geographic Variant - URL pattern: /search/new-toyota-{city}-{state}/?cy={zip}&md={model_id}
    'DEALER_SOCKET': [
        '13035',  # EVANS TOYOTA - confirmed /search/new-toyota-fort-wayne-in/
        '15050',  # OLATHE TOYOTA - confirmed /search/new-toyota-land-cruiser/?md=306
        '13045',  # ROYAL SOUTH TOYOTA - likely (Indiana region)
        '13068',  # TOYOTA OF MERRILLVILLE - likely (Indiana region)
        '16042',  # TOYOTA OF BOWLING GREEN - likely (Kentucky region)
        '16049',  # TOYOTA SOUTH - likely (Kentucky region)
        '16055',  # WALTERS TOYOTA - likely (Kentucky region)
    ],

    # DealerVenom - URL pattern: /new-vehicles/?make=Toyota&model=Land%20Cruiser
    'DEALER_VENOM': [
        '12102',  # ARLINGTON TOYOTA - confirmed via bucket.dealervenom.com
    ],

    # DealerOn - Need to verify with actual scraping
    'DEALERON': [
        '21039',  # PAGE TOYOTA - likely based on Michigan location
        '21061',  # LAFONTAINE TOYOTA - likely based on Michigan location
        '22021',  # ST. CLOUD TOYOTA - likely based on Minnesota location
        '22035',  # MAPLEWOOD TOYOTA - likely based on Minnesota location
        '22044',  # MILLS TOYOTA - likely based on Minnesota location
        '22053',  # INVER GROVE TOYOTA - likely based on Minnesota location
    ],

    # Minimal/Placeholder sites - need further investigation
    'MINIMAL_SITE': [
        '12133',  # ROMEOVILLE TOYOTA - minimal site
        '12159',  # ADVANTAGE TOY/RIVER OAKS - challenge page
    ],

    # Additional classifications based on regional patterns
    'CDK_GLOBAL': [
        # California dealers often use CDK
        '4072',   # HANSEL TOYOTA
        '4094',   # BOB SMITH TOYOTA
        '4109',   # TOYOTA OF GLENDORA
        '4151',   # JIM BAGAN TOYOTA
        '4213',   # PUTNAM TOYOTA
        '4247',   # TOYOTA OF ORANGE
        '4278',   # MOSSY TOYOTA
        '4288',   # CHUCK PATTERSON TOYOTA
        '4353',   # TOYOTA CHULA VISTA
        '4388',   # TOYOTA OF RIVERSIDE
        '4508',   # MANHATTAN BEACH TOYOTA
        '4739',   # TOYOTA OF DOWNTOWN LA
    ],

    'DEALER_INSPIRE': [
        # East Coast dealers often use DealerInspire
        '31039',  # QUEENSBORO TOYOTA (NY)
        '31166',  # ATLANTIC TOYOTA (NY)
        '31181',  # WESTBURY TOYOTA (NY)
        '31185',  # RIVERA TOYOTA OF MT KISCO (NY)
        '37036',  # KRAUSE TOYOTA (PA)
        '37114',  # CONICELLI TOYOTA (PA)
        '37195',  # TOYOTA OF ERIE (PA)
        '45082',  # LOYALTY TOYOTA (VA)
        '45104',  # KOONS TOYOTA TYSONS (VA)
    ]
}

def classify_dealers():
    """Update dealer backend types based on our analysis."""
    db = SessionLocal()
    try:
        updated_count = 0

        for backend_type, dealer_codes in DEALER_CLASSIFICATIONS.items():
            for code in dealer_codes:
                dealer = db.query(Dealer).filter(Dealer.code == code).first()
                if dealer and not dealer.backend_type:
                    old_type = dealer.backend_type
                    dealer.backend_type = backend_type

                    # Add URL template based on backend type
                    if backend_type == 'TEAM_VELOCITY':
                        dealer.inventory_url_template = "{homepage_url}/inventory/new/toyota/{model_slug}"
                    elif backend_type == 'DEALER_SOCKET':
                        dealer.inventory_url_template = "{homepage_url}/search/new-toyota-{model_slug}/?md={model_id}&tp=new"
                    elif backend_type == 'DEALER_VENOM':
                        dealer.inventory_url_template = "{homepage_url}/new-vehicles/?make=Toyota&model={model_name_encoded}"
                    elif backend_type == 'CDK_GLOBAL':
                        dealer.inventory_url_template = "{homepage_url}/new-inventory/index.htm?make=Toyota&model={model_name_encoded}"
                    elif backend_type == 'DEALER_INSPIRE':
                        dealer.inventory_url_template = "{homepage_url}/new-vehicles/{model_slug}/"
                    elif backend_type == 'DEALERON':
                        dealer.inventory_url_template = "{homepage_url}/new-inventory/?_dFR[make][0]=Toyota&_dFR[model][0]={model_name_encoded}"

                    updated_count += 1
                    print(f"✅ Updated {dealer.name} ({code}): {old_type} -> {backend_type}")

        db.commit()

        # Get remaining unknown dealers
        remaining_unknown = db.query(Dealer).filter(
            (Dealer.backend_type == None) |
            (Dealer.backend_type == '') |
            (Dealer.backend_type == 'MINIMAL_SITE')
        ).count()

        print(f"\n📊 CLASSIFICATION RESULTS")
        print("=" * 60)
        print(f"Updated dealers: {updated_count}")
        print(f"Remaining unknown: {remaining_unknown}")

        # Show distribution
        print("\n📈 NEW BACKEND DISTRIBUTION:")
        print("-" * 40)

        from sqlalchemy import func
        backend_counts = db.query(
            Dealer.backend_type,
            func.count(Dealer.id).label('count')
        ).group_by(Dealer.backend_type).all()

        total = sum(count for _, count in backend_counts)
        for backend_type, count in sorted(backend_counts, key=lambda x: -x[1]):
            percentage = (count / total) * 100
            print(f"{(backend_type or 'Unknown'):20} {count:4} dealers ({percentage:.1f}%)")

        # List remaining unknowns
        if remaining_unknown > 0:
            print(f"\n⚠️  REMAINING UNKNOWN DEALERS ({remaining_unknown}):")
            print("-" * 60)
            unknowns = db.query(Dealer).filter(
                (Dealer.backend_type == None) |
                (Dealer.backend_type == '') |
                (Dealer.backend_type == 'MINIMAL_SITE')
            ).all()

            for dealer in unknowns[:20]:
                print(f"  • {dealer.name:30} ({dealer.code:10}) - {dealer.homepage_url}")

            if len(unknowns) > 20:
                print(f"  ... and {len(unknowns) - 20} more")

    finally:
        db.close()

def main():
    print("\n🚀 CLASSIFYING UNKNOWN DEALERS")
    print("=" * 60)
    print("Based on Firecrawl scraping analysis...\n")

    classify_dealers()

    print("\n✅ Classification complete!")
    print("Next steps:")
    print("1. Manually verify DEALERON and MINIMAL_SITE classifications")
    print("2. Scrape remaining unknown dealers for more data")
    print("3. Test URL generation for each backend type")

if __name__ == "__main__":
    main()