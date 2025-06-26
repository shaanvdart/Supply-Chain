import pandas as pd
import numpy as np

# Load the unified dataset
combined_df = pd.read_csv("data/processed/unified_orders.csv")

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

# For categorical columns, fill with the most frequent value
if combined_df['delivery_status'].mode().size > 0:
    combined_df['delivery_status'] = combined_df['delivery_status'].fillna(combined_df['delivery_status'].mode()[0])
if combined_df['channel'].mode().size > 0:
    combined_df['channel'] = combined_df['channel'].fillna(combined_df['channel'].mode()[0])
combined_df['product_name'] = combined_df['product_name'].fillna('Unknown')

# For numerical columns, fill with the median value
combined_df['revenue'] = combined_df['revenue'].fillna(combined_df['revenue'].median())
combined_df['order_qty'] = combined_df['order_qty'].fillna(combined_df['order_qty'].median())

# 2. Function to parse dates based on country
def parse_order_date_by_country(row):
    """
    Parse the order date based on the country format.
    - India: YYYY-MM-DD (no time)
    - USA: YYYY-MM-DD HH:MM:SS (with time)
    - Others: Try flexible parsing
    """
    date_str = str(row['order_date'])
    
    if pd.isna(date_str) or date_str == 'nan':
        return pd.NaT
    
    try:
        if row['country'] == 'India':
            # India format: YYYY-MM-DD (no time component)
            return pd.to_datetime(date_str, format='%Y-%m-%d', errors='coerce')
        elif row['country'] == 'USA':
            # USA format: YYYY-MM-DD HH:MM:SS
            return pd.to_datetime(date_str, format='%Y-%m-%d %H:%M:%S', errors='coerce')
        else:
            # For unknown countries, try flexible parsing
            return pd.to_datetime(date_str, errors='coerce')
    except:
        # If all else fails, try pandas' general parsing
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
    original_df = pd.read_csv("data/processed/unified_orders.csv")
    problematic_indices = unparsed_dates.index
    print("\nOriginal order_date values for unparsed rows:")
    print(original_df.loc[problematic_indices, ['order_date', 'country']].head(10))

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
print(f"Unique channels: {combined_df['channel'].nunique()}")
print(f"Unique delivery statuses: {combined_df['delivery_status'].nunique()}")
print(f"Unique customer types: {combined_df['customer_type'].nunique()}")
print(f"Unique cities: {combined_df['city'].nunique()}")
print(f"Unique categories: {combined_df['category'].nunique()}")

# One-hot encode only columns with reasonable number of categories
categorical_cols = ['channel', 'delivery_status', 'customer_type', 'country']
combined_df = pd.get_dummies(combined_df, columns=categorical_cols, drop_first=True)

# For high-cardinality columns like city and category, use label encoding instead
from sklearn.preprocessing import LabelEncoder

le_city = LabelEncoder()
le_category = LabelEncoder()

combined_df['city_encoded'] = le_city.fit_transform(combined_df['city'])
combined_df['category_encoded'] = le_category.fit_transform(combined_df['category'])

# 6. Check and convert data types
# Ensure `order_qty`, `revenue`, and `order_date` are the correct data types
combined_df['order_qty'] = combined_df['order_qty'].astype(int)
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
        count = combined_df[col].sum()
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