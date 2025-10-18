#!/usr/bin/env python
"""
Database seeding script for Vehicle Inventory System.
This script loads real dealer and vehicle data from the provided files.
"""

import sys
import os
import pandas as pd
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import Base
from app.models import (
    Dealer,
    Vehicle,
    DealerInventory,
    InventoryStatus,
    ScrapingLog,
    PriceHistory
)

# Load environment variables
load_dotenv()

# Get database URL from environment or use default
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://vehicle_admin:vehicle_password@localhost:5432/vehicle_inventory")

# Create engine and session
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)

# Data file paths
docs_dir = Path("/Users/mark/vehicle-inventory-system/docs")
dealer_csv = docs_dir / "dealer_homepages.csv"
vehicle_file1 = docs_dir / "Vehicle Locator - 2025-09-26T124431.839.xlsx"
vehicle_file2 = docs_dir / "Vehicle Locator - 2025-09-26T124608.878.xlsx"


def create_database():
    """Create all database tables."""
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("✓ Database tables created")


def clear_database():
    """Clear existing data from database."""
    print("Clearing existing data...")
    db = SessionLocal()
    try:
        # Delete in correct order to respect foreign keys
        db.query(PriceHistory).delete()
        db.query(ScrapingLog).delete()
        db.query(DealerInventory).delete()
        db.query(Vehicle).delete()
        db.query(Dealer).delete()
        db.commit()
        print("✓ Existing data cleared")
    except Exception as e:
        print(f"✗ Error clearing data: {e}")
        db.rollback()
    finally:
        db.close()


def parse_price(price_str):
    """Convert price string to Decimal."""
    if pd.isna(price_str) or price_str is None:
        return None
    # Remove currency symbols and commas
    price_str = str(price_str).replace("$", "").replace(",", "")
    try:
        return Decimal(price_str)
    except:
        return None


def seed_dealers():
    """Load dealers from CSV file."""
    print("\nSeeding dealers...")
    db = SessionLocal()

    try:
        # Read dealer CSV
        dealer_df = pd.read_csv(dealer_csv)

        dealer_count = 0
        for _, row in dealer_df.iterrows():
            # Check if dealer already exists
            existing = db.query(Dealer).filter(Dealer.code == str(row['dealer_code'])).first()

            if not existing:
                dealer = Dealer(
                    name=row['name'],
                    code=str(row['dealer_code']),
                    homepage_url=row['website_url'],
                    backend_type=None,  # To be determined later
                    is_active=True,
                    scraping_enabled=True,
                    scraping_config={},
                    created_at=datetime.utcnow()
                )
                db.add(dealer)
                dealer_count += 1

        db.commit()
        print(f"✓ Seeded {dealer_count} dealers")

    except Exception as e:
        print(f"✗ Error seeding dealers: {e}")
        db.rollback()
    finally:
        db.close()

    return dealer_count


def seed_vehicles_and_inventory():
    """Load vehicles and inventory from Excel files."""
    print("\nSeeding vehicles and inventory...")
    db = SessionLocal()

    try:
        # Read both vehicle files
        print("  Reading vehicle files...")
        vehicle_df1 = pd.read_excel(vehicle_file1)
        vehicle_df2 = pd.read_excel(vehicle_file2)

        # Combine dataframes
        combined_df = pd.concat([vehicle_df1, vehicle_df2], ignore_index=True)
        print(f"  Found {len(combined_df)} total vehicle records")

        vehicle_count = 0
        inventory_count = 0
        skipped_count = 0

        # Process each vehicle record
        for idx, row in combined_df.iterrows():
            try:
                # Get VIN
                vin = str(row['VIN']).strip().upper()

                # Check if vehicle exists
                vehicle = db.query(Vehicle).filter(Vehicle.vin == vin).first()

                if not vehicle:
                    # Extract vehicle details
                    # Map exterior and interior colors
                    ext_color = str(row['Ext.']) if not pd.isna(row['Ext.']) else None
                    int_color = str(row['Int.']) if not pd.isna(row['Int.']) else None

                    # Parse MSRP and Invoice
                    msrp = parse_price(row['Total SRP'])
                    invoice = parse_price(row['Invoice'])

                    # Create vehicle
                    vehicle = Vehicle(
                        vin=vin,
                        make="Toyota",  # All vehicles in this dataset are Toyota
                        model=str(row['Model Name']),  # Land Cruiser
                        year=int(row['Yr.']),
                        trim=str(row['Model']) if not pd.isna(row['Model']) else None,
                        exterior_color=ext_color,
                        interior_color=int_color,
                        msrp=msrp,
                        invoice_price=invoice,
                        body_style="SUV",  # Land Cruiser is an SUV
                        created_at=datetime.utcnow()
                    )
                    db.add(vehicle)
                    vehicle_count += 1

                # Get dealer
                dealer_code = str(row['Dealer Code'])
                dealer = db.query(Dealer).filter(Dealer.code == dealer_code).first()

                if dealer:
                    # Check if inventory item exists
                    inventory = db.query(DealerInventory).filter(
                        DealerInventory.dealer_id == dealer.id,
                        DealerInventory.vin == vin
                    ).first()

                    if not inventory:
                        # Parse accessories total as additional cost
                        accessories_price = parse_price(row['Accessories']) if 'Accessories' in row else None

                        # Determine status based on Presold flag
                        if row['Presold'] == True:
                            status = InventoryStatus.PENDING
                        else:
                            status = InventoryStatus.AVAILABLE

                        # Calculate advertised price (MSRP + Accessories)
                        advertised_price = msrp
                        if accessories_price:
                            advertised_price = msrp + accessories_price if msrp else accessories_price

                        # Create inventory item
                        inventory = DealerInventory(
                            dealer_id=dealer.id,
                            vin=vin,
                            status=status,
                            advertised_price=advertised_price,
                            days_in_stock=int(row['DIS']) if not pd.isna(row['DIS']) else 0,
                            first_seen_date=datetime.utcnow(),
                            last_seen_date=datetime.utcnow(),
                            created_at=datetime.utcnow()
                        )

                        # Calculate price deltas
                        inventory.vehicle = vehicle
                        inventory.calculate_price_deltas()

                        db.add(inventory)
                        inventory_count += 1

                        # Add initial price history entry
                        price_history = PriceHistory(
                            dealer_id=dealer.id,
                            vin=vin,
                            advertised_price=advertised_price,
                            price_delta_msrp=inventory.price_delta_msrp,
                            price_delta_invoice=inventory.price_delta_invoice,
                            recorded_at=datetime.utcnow()
                        )
                        db.add(price_history)
                else:
                    print(f"  Warning: Dealer code {dealer_code} not found for VIN {vin}")
                    skipped_count += 1

                # Commit periodically
                if (idx + 1) % 100 == 0:
                    db.commit()
                    print(f"  Processed {idx + 1} records...")

            except Exception as e:
                print(f"  Error processing row {idx}: {e}")
                skipped_count += 1
                continue

        # Final commit
        db.commit()

        print(f"✓ Seeded {vehicle_count} vehicles")
        print(f"✓ Created {inventory_count} inventory items")
        if skipped_count > 0:
            print(f"  ⚠ Skipped {skipped_count} records due to errors")

    except Exception as e:
        print(f"✗ Error seeding vehicles: {e}")
        db.rollback()
    finally:
        db.close()

    return vehicle_count, inventory_count


def verify_seeding():
    """Verify the seeded data."""
    print("\nVerifying seeded data...")
    db = SessionLocal()

    try:
        # Count records
        dealer_count = db.query(Dealer).count()
        vehicle_count = db.query(Vehicle).count()
        inventory_count = db.query(DealerInventory).count()
        price_history_count = db.query(PriceHistory).count()

        print(f"\nDatabase Statistics:")
        print(f"  Dealers: {dealer_count}")
        print(f"  Vehicles: {vehicle_count}")
        print(f"  Inventory Items: {inventory_count}")
        print(f"  Price History Records: {price_history_count}")

        # Sample data
        print("\nSample Dealers:")
        dealers = db.query(Dealer).limit(5).all()
        for dealer in dealers:
            inv_count = db.query(DealerInventory).filter(
                DealerInventory.dealer_id == dealer.id
            ).count()
            print(f"  - {dealer.name} (Code: {dealer.code}): {inv_count} vehicles")

        # Price statistics
        from sqlalchemy import func

        price_stats = db.query(
            func.min(DealerInventory.advertised_price).label("min_price"),
            func.max(DealerInventory.advertised_price).label("max_price"),
            func.avg(DealerInventory.advertised_price).label("avg_price")
        ).filter(DealerInventory.advertised_price.isnot(None)).first()

        print(f"\nPrice Statistics:")
        print(f"  Min: ${price_stats.min_price:,.2f}")
        print(f"  Max: ${price_stats.max_price:,.2f}")
        print(f"  Avg: ${price_stats.avg_price:,.2f}")

        # Inventory status breakdown
        print("\nInventory Status:")
        status_counts = db.query(
            DealerInventory.status,
            func.count(DealerInventory.id)
        ).group_by(DealerInventory.status).all()

        for status, count in status_counts:
            print(f"  {status.value}: {count}")

    except Exception as e:
        print(f"✗ Error verifying data: {e}")
    finally:
        db.close()


def main():
    """Main execution function."""
    print("=" * 70)
    print("Vehicle Inventory System - Database Seeding")
    print("=" * 70)

    # Check if database should be cleared
    response = input("\nClear existing data before seeding? (y/N): ")
    if response.lower() == 'y':
        clear_database()

    # Create tables if needed
    create_database()

    # Seed data
    dealer_count = seed_dealers()
    vehicle_count, inventory_count = seed_vehicles_and_inventory()

    # Verify
    verify_seeding()

    print("\n" + "=" * 70)
    print("Seeding completed successfully!")
    print("=" * 70)
    print("\nYou can now:")
    print("1. Start the API server: uvicorn app.main:app --reload")
    print("2. View API docs at: http://localhost:8000/api/docs")
    print("3. Test the import endpoint with additional spreadsheets")


if __name__ == "__main__":
    main()