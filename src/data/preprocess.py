'''src/data/preprocess_data.py'''
import pandas as pd
import logging
from sklearn.preprocessing import LabelEncoder


logger = logging.getLogger(__name__)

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
    for col, dtype in schema.items():
        try:
            if dtype == "datetime":
                df[col] = pd.to_datetime(df[col], errors="coerce")
            elif dtype == "category":
                df[col] = df[col].astype("category")
            elif dtype == "float":
                df[col] = pd.to_numeric(df[col], errors="coerce")
            elif dtype == "int":
                df[col] = pd.to_numeric(df[col], errors="coerce", downcast="integer")
            logger.info(f"Cast column '{col}' to type '{dtype}'")
        except Exception as e:
            logger.warning(f"Failed to cast column '{col}': {e}")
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
