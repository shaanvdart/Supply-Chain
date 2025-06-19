'''src/tests/test_data_validation.py'''
import pytest
import pandas as pd

from src.utils.constants import DATA_PATH, CRITICAL_COLS, NUMERIC_COLS, CATEGORICAL_COLS
from src.validation.schema_check import check_missing_columns, summarize_nulls
from src.validation.anomalies import detect_outliers_iqr
from src.validation.normalization import encode_categorical, scale_numeric
from src.utils.schema_utils import load_schema

@pytest.fixture(scope="module")
def schema():
    return load_schema("configs/schema.yaml")

@pytest.fixture(scope="module")
def columns_schema(schema):
    return schema['columns']

@pytest.fixture(scope="module")
def real_df(columns_schema):
    df = pd.read_csv(DATA_PATH, encoding="ISO-8859-1")
    # Convert datetime columns
    datetime_cols = ['order date (DateOrders)', 'shipping date (DateOrders)']
    for col in datetime_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
    # Convert string columns to string dtype
    if columns_schema is not None:
        string_cols = [col for col, props in columns_schema.items() if props['type'] == 'string']
        for col in string_cols:
            if col in df.columns:
                df[col] = df[col].astype(str)
    return df

# === SCHEMA CHECK ===
def test_required_columns_present(real_df, columns_schema):
    required_cols = [col for col, props in columns_schema.items() if props.get('required')]
    missing = [col for col in required_cols if col not in real_df.columns]
    assert not missing, f"Missing required columns: {missing}"

def test_no_unexpected_columns(real_df, columns_schema):
    expected_cols = set(columns_schema.keys())
    unexpected = [col for col in real_df.columns if col not in expected_cols]
    assert not unexpected, f"Unexpected columns found: {unexpected}"

def test_column_types(real_df, columns_schema):
    for col, props in columns_schema.items():
        if col in real_df.columns:
            typ = props['type']
            if typ == "float":
                assert pd.api.types.is_float_dtype(real_df[col]) or pd.api.types.is_integer_dtype(real_df[col]), \
                    f"Column '{col}' expected float but got {real_df[col].dtype}"
            elif typ == "int":
                assert pd.api.types.is_integer_dtype(real_df[col]), \
                    f"Column '{col}' expected int but got {real_df[col].dtype}"
            elif typ == "datetime":
                assert pd.api.types.is_datetime64_any_dtype(real_df[col]), \
                    f"Column '{col}' expected datetime but got {real_df[col].dtype}"
            elif typ == "string":
                assert real_df[col].dtype == object or pd.api.types.is_string_dtype(real_df[col]), \
                    f"Column '{col}' expected string but got {real_df[col].dtype}"

# Edge-case test: check for mixed types in string columns
def test_no_mixed_types_in_string_columns(real_df, columns_schema):
    import numpy as np
    for col, props in columns_schema.items():
        if col in real_df.columns and props['type'] == 'string':
            unique_types = set(type(x) for x in real_df[col] if not pd.isnull(x))
            assert len(unique_types) == 1 and (str in unique_types or np.str_ in unique_types), \
                f"Column '{col}' contains mixed types: {unique_types}"

# Edge-case test: check for failed coercion in datetime columns
def test_no_failed_datetime_coercion(real_df, columns_schema):
    for col, props in columns_schema.items():
        if col in real_df.columns and props['type'] == 'datetime':
            n_failed = real_df[col].isnull().sum()
            assert n_failed == 0, f"Column '{col}' has {n_failed} failed datetime conversions (nulls after coercion)"



def test_no_nulls_in_required(real_df, columns_schema):
    from src.utils.validation import check_required_nulls
    nulls = check_required_nulls(real_df, columns_schema)
    assert not nulls, f"Null values found in required columns: {nulls}"


# === NULL CHECK ===
def test_null_summary(real_df):
    from src.validation.schema_check import summarize_nulls
    from src.utils.constants import CRITICAL_COLS
    # Only check columns that exist in the dataframe
    present_cols = [col for col in CRITICAL_COLS if col in real_df.columns]
    nulls = summarize_nulls(real_df, present_cols)
    assert isinstance(nulls, dict)
    for col in present_cols:
        assert col in nulls


# === OUTLIER CHECK ===

def test_detect_outliers_known():
    import pandas as pd
    from src.utils.validation import detect_outliers_iqr
    # Synthetic data with known outliers
    df = pd.DataFrame({'val': [10, 12, 12, 13, 14, 15, 100]})
    outliers = detect_outliers_iqr(df, 'val')
    assert 100 in outliers['val'].values, 'Known outlier not detected'
    # Do not require 10 as outlier with default multiplier

def test_detect_outliers_all_numeric(real_df):
    from src.utils.validation import detect_outliers_iqr
    from src.utils.constants import NUMERIC_COLS
    for col in NUMERIC_COLS:
        outliers = detect_outliers_iqr(real_df, col)
        assert isinstance(outliers, pd.DataFrame)
        assert set(outliers.columns).issubset(set(real_df.columns))

def test_remove_outliers():
    import pandas as pd
    from src.utils.validation import remove_outliers_iqr
    df = pd.DataFrame({'val': [10, 12, 12, 13, 14, 15, 100]})
    df_clean = remove_outliers_iqr(df, 'val')
    assert 100 not in df_clean['val'].values, 'Outlier not removed'
    # Do not require 10 to be removed with default multiplier

@pytest.mark.parametrize("col", ["Benefit per order", "Sales per customer"])
def test_detect_outliers(real_df, col):
    outliers = detect_outliers_iqr(real_df, col)
    assert isinstance(outliers, pd.DataFrame)
    assert set(outliers.columns).issubset(set(real_df.columns))


# === ENCODING CHECK ===
def test_encode_categoricals(real_df):
    df_copy = real_df.copy().dropna(subset=CATEGORICAL_COLS)
    enc_map = encode_categorical(df_copy, CATEGORICAL_COLS)
    for col in CATEGORICAL_COLS:
        # Encoded column exists
        assert f"{col}_enc" in df_copy.columns, f"Encoded column missing: {col}_enc"
        # Encoded column is integer dtype
        assert df_copy[f"{col}_enc"].dtype in [int, "int32", "int64"], f"Encoded column {col}_enc not integer type"
        # All categories are mapped
        unique_cats = set(df_copy[col].astype(str).unique())
        mapped_cats = set(enc_map[col].keys())
        assert unique_cats.issubset(mapped_cats), f"Not all categories mapped for {col}"

def test_encode_unseen_category():
    import pandas as pd
    from src.utils.validation import encode_categorical_columns
    df = pd.DataFrame({'cat': ['A', 'B', 'C']})
    enc_map = encode_categorical_columns(df, ['cat'])
    # Simulate unseen category
    unseen_df = pd.DataFrame({'cat': ['A', 'B', 'D']})
    le_mapping = enc_map['cat']
    mapped = [le_mapping.get(str(val), -1) for val in unseen_df['cat']]
    assert mapped[-1] == -1, 'Unseen category not handled as -1'



# === SCALING CHECK (MinMax & Standard) ===
@pytest.mark.parametrize("method", ["MinMax", "Standard"])
def test_scale_numeric(real_df, method):
    df_clean = real_df.dropna(subset=NUMERIC_COLS)
    df_scaled = scale_numeric(df_clean, NUMERIC_COLS, method=method)
    for col in NUMERIC_COLS:
        scaled_col = f"{col}_{method}"
        assert scaled_col in df_scaled.columns
        assert pd.api.types.is_float_dtype(df_scaled[scaled_col])
