import pytest
import pandas as pd
import numpy as np

from src.utils.constants import DATA_PATH, NUMERIC_COLS, CATEGORICAL_COLS
from src.validation.normalization import encode_categorical, scale_numeric

@pytest.fixture(scope="module")
def raw_data():
    """Load the actual dataset from disk."""
    return pd.read_csv(DATA_PATH, encoding="ISO-8859-1")

# === Test: Encoding ===
def test_encode_categorical_columns(raw_data):
    df = raw_data.copy().dropna(subset=CATEGORICAL_COLS)
    mappings = encode_categorical(df, CATEGORICAL_COLS)
    
    assert isinstance(mappings, dict)
    for col in CATEGORICAL_COLS:
        enc_col = f"{col}_enc"
        assert enc_col in df.columns
        assert pd.api.types.is_integer_dtype(df[enc_col])
        assert col in mappings
        assert isinstance(mappings[col], dict)

# === Test: Scaling ===
@pytest.mark.parametrize("method", ["MinMax", "Standard"])
def test_scale_numeric_columns(raw_data, method):
    df = raw_data.copy().dropna(subset=NUMERIC_COLS)
    df_scaled = scale_numeric(df, NUMERIC_COLS, method=method)
    
    for col in NUMERIC_COLS:
        scaled_col = f"{col}_{method}"
        assert scaled_col in df_scaled.columns
        assert pd.api.types.is_float_dtype(df_scaled[scaled_col])
        # Value sanity check
        if method == "MinMax":
            assert df_scaled[scaled_col].between(0, 1).all()
        elif method == "Standard":
            # mean ~ 0, std ~ 1 (not strict due to dropna & real data noise)
            mean_val = df_scaled[scaled_col].mean()
            std_val = df_scaled[scaled_col].std()
            assert abs(mean_val) < 0.2
            assert 0.8 < std_val < 1.2
