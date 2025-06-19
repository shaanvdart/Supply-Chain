'''src/data/preprocess_data.py'''
import pandas as pd
import logging
from sklearn.preprocessing import LabelEncoder
from src.utils.schema_utils import load_schema


logger = logging.getLogger(__name__)

# === Load schema ===
schema = load_schema("configs/schema.yaml")
columns_schema = schema['columns']

def drop_missing_and_duplicates(df: pd.DataFrame, required_cols: list) -> pd.DataFrame:
    """
    Drops rows with nulls in required columns and removes duplicates.
    """
    row_before = len(df)
    df_clean = df.dropna(subset=required_cols).drop_duplicates()
    row_after = len(df_clean)
    logger.info(f"Cleaned data: {row_before - row_after} rows removed")
    return df_clean

def parse_dates(df: pd.DataFrame, date_column: str, new_col: str = "Parsed Date") -> pd.DataFrame:
    """
    Parses date strings into datetime objects.
    """
    try:
        df[new_col] = pd.to_datetime(df[date_column], errors="raise")
        logger.info(f"Successfully parsed {date_column} to {new_col}")
        return df
    except Exception as e:
        logger.error(f"Date parsing failed for {date_column}: {e}")
        raise

def enforce_column_types(df: pd.DataFrame, schema: dict) -> pd.DataFrame:
    """
    Casts columns to types defined in a schema dict.
    """
    for col, props in columns_schema.items():
        if col in df.columns:
            typ = props['type']
            try:
                if typ == "float":
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                elif typ == "int":
                    df[col] = pd.to_numeric(df[col], errors="coerce", downcast="integer")
                elif typ == "datetime":
                    df[col] = pd.to_datetime(df[col], errors="coerce")
                elif typ == "string":
                    df[col] = df[col].astype(str)
            except Exception as e:
                logger.warning(f"Failed to cast column '{col}' to type '{typ}': {e}")
    return df

def check_required_columns(df: pd.DataFrame, columns_schema: dict):
    required_cols = [col for col, props in columns_schema.items() if props.get('required')]
    missing = [col for col in required_cols if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

def check_no_unexpected_columns(df: pd.DataFrame, columns_schema: dict):
    expected_cols = set(columns_schema.keys())
    unexpected = [col for col in df.columns if col not in expected_cols]
    if unexpected:
        raise ValueError(f"Unexpected columns found: {unexpected}")

def check_no_nulls_in_required(df: pd.DataFrame, columns_schema: dict):
    required_cols = [col for col, props in columns_schema.items() if props.get('required')]
    for col in required_cols:
        if df[col].isnull().any():
            raise ValueError(f"Null values found in required column: {col}")

def drop_missing_and_duplicates(df: pd.DataFrame, required_cols: list) -> pd.DataFrame:
    """
    Drops rows with nulls in required columns and removes duplicates.
    """
    row_before = len(df)
    df_clean = df.dropna(subset=required_cols).drop_duplicates()
    row_after = len(df_clean)
    logger.info(f"Cleaned data: {row_before - row_after} rows removed")
    return df_clean

def preprocess_raw_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Full preprocessing pipeline using schema-driven validation and type enforcement.
    """
    # Step 1: Check columns
    check_required_columns(df, columns_schema)
    check_no_unexpected_columns(df, columns_schema)
    # Step 2: Enforce types
    df = enforce_column_types(df, columns_schema)
    # Step 3: Null checks
    check_no_nulls_in_required(df, columns_schema)
    # Step 4: Drop missing/duplicates (optional, or as needed)
    required_cols = [col for col, props in columns_schema.items() if props.get('required')]
    df = drop_missing_and_duplicates(df, required_cols)
    return df


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds date-based and lag features to the dataframe.
    """
    df["Parsed Date"] = pd.to_datetime(df["order date (DateOrders)"])
    df["Month"] = df["Parsed Date"].dt.month
    df["DayOfWeek"] = df["Parsed Date"].dt.dayofweek
    df["IsWeekend"] = df["DayOfWeek"] >= 5

    df = df.sort_values("Parsed Date")
    df["RollingMean7"] = df["Sales per customer"].rolling(window=7, min_periods=1).mean()
    df["Lag1"] = df["Sales per customer"].shift(1)

    return df.dropna(subset=["RollingMean7", "Lag1"])

def encode_categoricals(df: pd.DataFrame, cat_cols: list) -> pd.DataFrame:
    """
    Label-encodes categorical features.
    """
    for col in cat_cols:
        le = LabelEncoder()
        df[col] = le.fit_transform(df[col].astype(str))
    return df
