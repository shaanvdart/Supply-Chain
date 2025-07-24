import pandas as pd
import numpy as np
import glob
import os

# Load the unified dataset

raw_folder = "data/raw"
csv_files = [f for f in glob.glob(os.path.join(raw_folder, "*.csv")) if not f.endswith('.DS_Store')]
print(f"Loading and concatenating the following CSV files from {raw_folder}:")
for f in csv_files:
    print(f" - {f}")

# Define synthetic schema columns (as seen in your synthetic datasets)
synthetic_columns = [
    'order_id', 'order_date', 'customer_id', 'city', 'product_id', 'product_name', 'category',
    'order_qty', 'revenue', 'order_year', 'order_month', 'order_day', 'order_day_of_week',
    'is_late', 'channel_Retail', 'delivery_status_Late delivery', 'delivery_status_Late or partial',
    'delivery_status_On-time full', 'delivery_status_Shipping canceled', 'delivery_status_Shipping on time',
    'customer_type_Enterprise', 'country_USA', 'city_encoded', 'category_encoded'
]

# Map DataCo columns to synthetic schema where possible
map_dataco_to_synthetic = {
    'Order Id': 'order_id',
    'order date (DateOrders)': 'order_date',
    'Order Customer Id': 'customer_id',
    'Order City': 'city',
    'Product Card Id': 'product_id',
    'Product Name': 'product_name',
    'Category Name': 'category',
    'Order Item Quantity': 'order_qty',
    'Sales': 'revenue',
    'Delivery Status': 'delivery_status',
    'Order Country': 'country',
    # Add more mappings as needed
}

all_dfs = []
for f in csv_files:
    try:
        try:
            df = pd.read_csv(f, encoding='utf-8')
        except UnicodeDecodeError:
            print(f"  ⚠️ utf-8 decode failed for {f}, trying latin1...")
            df = pd.read_csv(f, encoding='latin1')
        print(f"\n- {f}:")
        print(f"  Columns: {list(df.columns)}")
        # Detect if synthetic (by presence of 'order_id' and 'order_date')
        if set(['order_id', 'order_date']).issubset(df.columns):
            # Already synthetic format, keep all columns
            all_dfs.append(df)
        else:
            # DataCo or other raw, harmonize to synthetic schema
            df = df.rename(columns=map_dataco_to_synthetic)
            # Add missing synthetic columns with default values
            for col in synthetic_columns:
                if col not in df.columns:
                    if col in ['order_qty', 'revenue', 'order_year', 'order_month', 'order_day', 'order_day_of_week', 'is_late', 'city_encoded', 'category_encoded']:
                        df[col] = 0
                    else:
                        df[col] = ''
            # Optionally, derive year/month/day from order_date if possible
            if 'order_date' in df.columns:
                try:
                    dt = pd.to_datetime(df['order_date'], errors='coerce')
                    df['order_year'] = dt.dt.year.fillna(0).astype(int)
                    df['order_month'] = dt.dt.month.fillna(0).astype(int)
                    df['order_day'] = dt.dt.day.fillna(0).astype(int)
                    df['order_day_of_week'] = dt.dt.dayofweek.fillna(0).astype(int)
                except Exception as e:
                    print(f"  ⚠️ Could not parse order_date for year/month/day: {e}")
            all_dfs.append(df[synthetic_columns])
    except Exception as e:
        print(f"  ⚠️ Error reading {f}: {e}")

if not all_dfs:
    raise RuntimeError("No CSVs loaded!")

# Concatenate using outer join to preserve all columns
combined_df = pd.concat(all_dfs, join='outer', ignore_index=True)
print(f"\nCombined {len(all_dfs)} files with columns: {list(combined_df.columns)}")

# 1. Handle missing values
# Check for missing values
missing_values = combined_df.isnull().sum()
print("Missing values before cleaning:")
print(missing_values)

# Handle missing `order_date` (drop rows with missing date)
combined_df = combined_df.dropna(subset=['order_date'])

# Handle other missing values by filling with reasonable defaults
# Fix the FutureWarning by avoiding chained assignment
combined_df = combined_df.copy()  # Create a proper copy to avoid chained assignment warnings

# For categorical columns, fill with the most frequent value if they exist
for cat_col in ['delivery_status', 'channel', 'product_name', 'customer_type', 'category', 'city']:
    if cat_col in combined_df.columns:
        mode_val = combined_df[cat_col].mode()
        fill_val = mode_val[0] if not mode_val.empty else 'Unknown'
        combined_df[cat_col] = combined_df[cat_col].fillna(fill_val)

# For numerical columns, fill with the median value if they exist
for num_col in ['revenue', 'order_qty', 'order_year', 'order_month', 'order_day', 'order_day_of_week', 'city_encoded', 'category_encoded']:
    if num_col in combined_df.columns:
        combined_df[num_col] = combined_df[num_col].fillna(combined_df[num_col].median())

# 2. Function to parse dates based on country
def parse_order_date_by_country(row):
    """
    Parse the order date based on the country format if country is present, else use flexible parsing.
    - India: YYYY-MM-DD (no time)
    - USA: YYYY-MM-DD HH:MM:SS (with time)
    - Others or missing: Try flexible parsing
    """
    date_str = str(row['order_date'])
    country = row['country'] if 'country' in row and pd.notna(row['country']) else None
    if pd.isna(date_str) or date_str == 'nan':
        return pd.NaT
    try:
        if country == 'India':
            return pd.to_datetime(date_str, format='%Y-%m-%d', errors='coerce')
        elif country == 'USA':
            return pd.to_datetime(date_str, format='%Y-%m-%d %H:%M:%S', errors='coerce')
        else:
            return pd.to_datetime(date_str, errors='coerce')
    except:
        return pd.to_datetime(date_str, errors='coerce')

# Apply the function to parse `order_date`
print("Parsing order dates...")
combined_df['order_date_parsed'] = combined_df.apply(parse_order_date_by_country, axis=1)

# Replace the original order_date column with the parsed one
combined_df['order_date'] = combined_df['order_date_parsed']
combined_df = combined_df.drop('order_date_parsed', axis=1)

# Check for any remaining unparsed dates
unparsed_dates = combined_df[combined_df['order_date'].isna()]
if len(unparsed_dates) > 0:
    print(f"Warning: {len(unparsed_dates)} rows have unparsed dates")
    print("Sample unparsed rows:")
    print(unparsed_dates[['order_date', 'country']].head())
    
    # Let's check what the original order_date values were for these rows
    # Load the original data to investigate

# Drop rows with unparsed dates
combined_df = combined_df.dropna(subset=['order_date'])

# Show country distribution before encoding
print(f"\nCountry distribution before encoding:")
print(combined_df['country'].value_counts())

# 3. Feature Engineering
# Extracting year, month, day, and day of the week from the `order_date`
combined_df['order_year'] = combined_df['order_date'].dt.year
combined_df['order_month'] = combined_df['order_date'].dt.month
combined_df['order_day'] = combined_df['order_date'].dt.day
combined_df['order_day_of_week'] = combined_df['order_date'].dt.dayofweek  # 0=Monday, 6=Sunday

# Create a new feature: is_late (True if "Late" in delivery_status)
combined_df['is_late'] = combined_df['delivery_status'].apply(lambda x: 1 if 'Late' in str(x) else 0)

# 4. Standardize text columns (e.g., `city`, `category`, `product_name`)
combined_df['city'] = combined_df['city'].astype(str).str.strip().str.title()
combined_df['category'] = combined_df['category'].astype(str).str.strip().str.title()
combined_df['product_name'] = combined_df['product_name'].astype(str).str.strip().str.title()

# 5. Encoding Categorical Variables
# One-hot encode categorical features like 'channel', 'delivery_status', 'customer_type'
# Note: Avoid encoding 'city' and 'category' if they have too many unique values
print("Encoding categorical variables...")

# Check unique values in categorical columns
if 'channel' in combined_df.columns:
    print(f"Unique channels: {combined_df['channel'].nunique()}")
else:
    print("No 'channel' column found in combined_df.")
if 'delivery_status' in combined_df.columns:
    print(f"Unique delivery statuses: {combined_df['delivery_status'].nunique()}")
else:
    print("No 'delivery_status' column found in combined_df.")
if 'customer_type' in combined_df.columns:
    print(f"Unique customer types: {combined_df['customer_type'].nunique()}")
else:
    print("No 'customer_type' column found in combined_df.")
if 'city' in combined_df.columns:
    print(f"Unique cities: {combined_df['city'].nunique()}")
else:
    print("No 'city' column found in combined_df.")
if 'category' in combined_df.columns:
    print(f"Unique categories: {combined_df['category'].nunique()}")
else:
    print("No 'category' column found in combined_df.")

# One-hot encode only columns that exist and have reasonable number of categories
categorical_cols = [col for col in ['channel', 'delivery_status', 'customer_type', 'country'] if col in combined_df.columns]
if categorical_cols:
    combined_df = pd.get_dummies(combined_df, columns=categorical_cols, drop_first=True)

# For high-cardinality columns like city and category, use label encoding if they exist
from sklearn.preprocessing import LabelEncoder

if 'city' in combined_df.columns:
    le_city = LabelEncoder()
    combined_df['city_encoded'] = le_city.fit_transform(combined_df['city'])
if 'category' in combined_df.columns:
    le_category = LabelEncoder()
    combined_df['category_encoded'] = le_category.fit_transform(combined_df['category'])

# 6. Check and convert data types
# Ensure `order_qty`, `revenue`, and `order_date` are the correct data types if they exist
if 'order_qty' in combined_df.columns:
    combined_df['order_qty'] = combined_df['order_qty'].astype(int)
if 'revenue' in combined_df.columns:
    combined_df['revenue'] = combined_df['revenue'].astype(float)

# 7. Remove duplicate rows
print(f"Rows before removing duplicates: {len(combined_df)}")
combined_df = combined_df.drop_duplicates()
print(f"Rows after removing duplicates: {len(combined_df)}")

# 8. Final data quality checks
print("\nFinal data quality checks:")
print(f"Date range: {combined_df['order_date'].min()} to {combined_df['order_date'].max()}")
print(f"Total orders: {len(combined_df)}")

# Check for country columns after one-hot encoding
country_cols = [col for col in combined_df.columns if col.startswith('country_')]
if country_cols:
    print("Country distribution (after one-hot encoding):")
    for col in country_cols:
        try:
            count = pd.to_numeric(combined_df[col], errors='coerce').fillna(0).astype(int).sum()
        except Exception as e:
            print(f"  ⚠️ Could not sum column '{col}': {e}")
            count = 'N/A'
        country_name = col.replace('country_', '')
        print(f"  {country_name}: {count}")
else:
    print("No country columns found after encoding")

# Save the cleaned dataset
combined_df.to_csv("data/processed/dataset.csv", index=False)

print(f"\n✅ Preprocessing complete. Cleaned dataset saved.")
print(f"📊 Dataset shape: {combined_df.shape}")
print(f"📋 Columns: {list(combined_df.columns)}")

# Display first few rows to verify
print("\nFirst 5 rows of processed data:")
print(combined_df.head())