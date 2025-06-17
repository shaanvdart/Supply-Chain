'''src/tests/test_data_validation.py'''
import pytest
import pandas as pd

from src.utils.constants import DATA_PATH, CRITICAL_COLS, NUMERIC_COLS, CATEGORICAL_COLS
from src.validation.schema_check import check_missing_columns, summarize_nulls
from src.validation.anomalies import detect_outliers_iqr
from src.validation.normalization import encode_categorical, scale_numeric

@pytest.fixture(scope="module")
def real_df():
    """Load real dataset from path."""
    return pd.read_csv(DATA_PATH, encoding="ISO-8859-1")


# === SCHEMA CHECK ===
def test_missing_columns(real_df):
    missing = check_missing_columns(real_df, CRITICAL_COLS)
    assert isinstance(missing, list)
    assert all(col not in real_df.columns for col in missing)  # Ensure they are truly missing


# === NULL CHECK ===
def test_null_summary(real_df):
    nulls = summarize_nulls(real_df, CRITICAL_COLS)
    assert isinstance(nulls, dict)
    for col in CRITICAL_COLS:
        assert col in nulls


# === OUTLIER CHECK ===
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
        assert col in enc_map
        assert all(f"{col}_enc" in df_copy.columns for col in CATEGORICAL_COLS)
        assert df_copy[f"{col}_enc"].dtype in [int, "int32", "int64"]


# === SCALING CHECK (MinMax & Standard) ===
@pytest.mark.parametrize("method", ["MinMax", "Standard"])
def test_scale_numeric(real_df, method):
    df_clean = real_df.dropna(subset=NUMERIC_COLS)
    df_scaled = scale_numeric(df_clean, NUMERIC_COLS, method=method)
    for col in NUMERIC_COLS:
        scaled_col = f"{col}_{method}"
        assert scaled_col in df_scaled.columns
        assert pd.api.types.is_float_dtype(df_scaled[scaled_col])
