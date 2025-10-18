#!/usr/bin/env python
"""Script to examine the real data files."""

import pandas as pd
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Paths to data files
docs_dir = Path("/Users/mark/vehicle-inventory-system/docs")
dealer_csv = docs_dir / "dealer_homepages.csv"
vehicle_file1 = docs_dir / "Vehicle Locator - 2025-09-26T124431.839.xlsx"
vehicle_file2 = docs_dir / "Vehicle Locator - 2025-09-26T124608.878.xlsx"

print("=" * 70)
print("EXAMINING DEALER HOMEPAGES")
print("=" * 70)

# Read dealer homepages
dealer_df = pd.read_csv(dealer_csv)
print(f"Total dealers: {len(dealer_df)}")
print(f"Columns: {list(dealer_df.columns)}")
print("\nFirst 5 dealers:")
print(dealer_df.head())
print(f"\nDealer codes range: {dealer_df['dealer_code'].min()} - {dealer_df['dealer_code'].max()}")

print("\n" + "=" * 70)
print("EXAMINING VEHICLE LOCATOR 1")
print("=" * 70)

# Read first vehicle file
vehicle_df1 = pd.read_excel(vehicle_file1)
print(f"Total vehicles in file 1: {len(vehicle_df1)}")
print(f"Columns: {list(vehicle_df1.columns)}")
print("\nFirst 5 rows:")
print(vehicle_df1.head())

# Check for dealer codes in vehicle data
if 'Dealer Code' in vehicle_df1.columns:
    unique_dealers = vehicle_df1['Dealer Code'].unique()
    print(f"\nUnique dealers in vehicle file 1: {len(unique_dealers)}")
    print(f"Sample dealer codes: {unique_dealers[:10]}")

# Check data types and nulls
print("\nData types and null counts:")
print(vehicle_df1.info())

print("\n" + "=" * 70)
print("EXAMINING VEHICLE LOCATOR 2")
print("=" * 70)

# Read second vehicle file
vehicle_df2 = pd.read_excel(vehicle_file2)
print(f"Total vehicles in file 2: {len(vehicle_df2)}")
print(f"Columns match file 1: {list(vehicle_df1.columns) == list(vehicle_df2.columns)}")

# Combine both files to see total unique vehicles
combined_df = pd.concat([vehicle_df1, vehicle_df2], ignore_index=True)
print(f"\nTotal vehicles combined: {len(combined_df)}")
if 'VIN' in combined_df.columns:
    print(f"Unique VINs: {combined_df['VIN'].nunique()}")
    # Check for duplicates
    duplicates = combined_df[combined_df.duplicated(subset=['VIN'], keep=False)]
    print(f"Duplicate VINs: {len(duplicates)}")

# Sample of column values
print("\nSample values from key columns:")
# Map expected column names to actual column names
column_mapping = {
    'VIN': 'VIN',
    'Make': 'Model Name',
    'Model': 'Model',
    'Year': 'Yr.',
    'MSRP': 'Total SRP',
    'Invoice': 'Invoice',
    'Dealer Code': 'Dealer Code'
}

for display_name, actual_col in column_mapping.items():
    if actual_col in vehicle_df1.columns:
        non_null = vehicle_df1[actual_col].dropna()
        if len(non_null) > 0:
            print(f"\n{display_name} (column: {actual_col}):")
            print(f"  Sample: {non_null.iloc[0] if len(non_null) > 0 else 'N/A'}")
            if actual_col in ['Total SRP', 'Invoice']:
                # Convert string prices to numeric
                try:
                    numeric = non_null.str.replace(',', '').str.replace('$', '').astype(float)
                    print(f"  Range: ${numeric.min():,.0f} - ${numeric.max():,.0f}")
                except:
                    pass

# Check dealer codes match between files
if 'Dealer Code' in vehicle_df1.columns:
    vehicle_dealers = set(combined_df['Dealer Code'].unique())
    csv_dealers = set(dealer_df['dealer_code'].values)

    print("\n" + "=" * 70)
    print("DEALER MATCHING ANALYSIS")
    print("=" * 70)
    print(f"Dealers in vehicle files: {len(vehicle_dealers)}")
    print(f"Dealers in homepage CSV: {len(csv_dealers)}")
    print(f"Dealers in vehicles but not in CSV: {len(vehicle_dealers - csv_dealers)}")
    print(f"Dealers in CSV but not in vehicles: {len(csv_dealers - vehicle_dealers)}")

    if vehicle_dealers - csv_dealers:
        print(f"\nSample missing from CSV: {list(vehicle_dealers - csv_dealers)[:5]}")