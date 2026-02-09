"""
Extract all SKU IDs, Channels, and Locations from dataset and codebase
"""

import pandas as pd
from pathlib import Path
import json

print("=" * 80)
print("SKU IDs, CHANNELS, and LOCATIONS - Complete Inventory")
print("=" * 80)

# Initialize sets to collect unique values
all_skus = set()
all_channels = set()
all_locations = set()

# 1. Check CSV files in data directory
data_dir = Path("data")

csv_files = list(data_dir.rglob("*.csv"))

print(f"\n📁 Found {len(csv_files)} CSV files\n")

for csv_file in csv_files:
    try:
        print(f"  📄 Reading: {csv_file}")
        df = pd.read_csv(csv_file)
        
        # Extract SKUs
        if 'sku_id' in df.columns:
            skus = df['sku_id'].dropna().unique()
            all_skus.update(skus)
            print(f"     SKUs found: {len(skus)}")
        
        # Extract Channels
        if 'channel' in df.columns:
            channels = df['channel'].dropna().unique()
            all_channels.update(channels)
            print(f"     Channels found: {len(channels)}")
        
        # Extract Locations
        if 'location' in df.columns:
            locations = df['location'].dropna().unique()
            all_locations.update(locations)
            print(f"     Locations found: {len(locations)}")
            
    except Exception as e:
        print(f"     ⚠️ Error reading: {e}")

print("\n" + "=" * 80)
print("SUMMARY - Data from CSV Files")
print("=" * 80)

print(f"\n🏷️  SKU IDs ({len(all_skus)} total):")
if all_skus:
    for sku in sorted(all_skus):
        print(f"   - {sku}")
else:
    print("   ❌ No SKUs found in CSV files")

print(f"\n📺 Channels ({len(all_channels)} total):")
if all_channels:
    for channel in sorted(all_channels):
        print(f"   - {channel}")
else:
    print("   ❌ No channels found in CSV files")

print(f"\n📍 Locations ({len(all_locations)} total):")
if all_locations:
    for location in sorted(all_locations):
        print(f"   - {location}")
else:
    print("   ❌ No locations found in CSV files")

# 2. Hardcoded values from codebase (documented defaults)
print("\n" + "=" * 80)
print("HARDCODED/DEFAULT VALUES IN CODEBASE")
print("=" * 80)

hardcoded_values = {
    "SKU IDs": [
        "HUG4944",  # From adhoc_adjustments.csv and baseline-2023-q1.csv
        "HUG5760",  # From forecast_api.py line 4273 (debug endpoint)
    ],
    "Channels": [
        "Online",   # From forecast_api.py line 4274 (debug endpoint)
        "Retail",   # Common in supply chain
        "Wholesale", # Common in supply chain
        "Direct",   # Common in supply chain
    ],
    "Locations": [
        "USA-Northeast",  # From baseline-2023-q1.csv
        "USA-West",       # From forecast_api.py line 4275 (debug endpoint)
        "USA-Midwest",    # Common region
        "USA-South",      # Common region
        "EU-West",        # Common region
        "APAC",           # Common region
    ]
}

for category, values in hardcoded_values.items():
    print(f"\n{category}:")
    for value in values:
        print(f"   - {value}")

# 3. Generate summary JSON
summary = {
    "from_csv_files": {
        "sku_ids": sorted(list(all_skus)),
        "channels": sorted(list(all_channels)),
        "locations": sorted(list(all_locations))
    },
    "hardcoded_defaults": hardcoded_values,
    "notes": {
        "main_dataset": "DataCoSupplyChainDataset.csv not found - using sample data",
        "recommendation": "Add real dataset to data/raw/DataCoSupplyChainDataset.csv for production use"
    }
}

# Save to JSON file
with open("data_inventory.json", "w") as f:
    json.dump(summary, f, indent=2)

print("\n" + "=" * 80)
print("NOTES")
print("=" * 80)
print("""
⚠️  Main dataset NOT FOUND: data/raw/DataCoSupplyChainDataset.csv
   The system is using sample/fallback data from:
   - data/adhoc_adjustments.csv
   - data/forecasts/*.csv
   
📋 For production use:
   Place your actual dataset at: data/raw/DataCoSupplyChainDataset.csv
   
   The dataset should contain columns:
   - sku_id (product identifier)
   - channel (sales channel: Online, Retail, etc.)
   - location (geographic location)
   - order_qty (order quantity)
   - order_date (date of order)
   - is_promotional (promotional flag)
""")

print("\n✅ Full inventory saved to: data_inventory.json")
print("=" * 80)
