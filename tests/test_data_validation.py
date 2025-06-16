import pytest
import pandas as pd
import numpy as np

from src.utils.validation import (
    scale_numeric_columns,
    encode_categorical_columns,
    detect_outliers_iqr,
)
from src.utils.constants import NUMERIC_COLS, CATEGORICAL_COLS

# === Fixtures ===
@pytest.fixture
def sample_df():
    return pd.DataFrame({
        "Benefit per order": [100.0, 200.0, 300.0],
        "Sales per customer": [500.0, 1000.0, 1500.0],
        "Type": ["Express", "Standard", "Express"],
        "Delivery Status": ["Late", "On-time", "Late"],
        "Category Name": ["Furniture", "Office Supplies", "Technology"],
        "Customer City": ["New York", "Chicago", "New York"]
    })

# === #50 Scaling Tests ===
def test_minmax_scaling(sample_df):
    scaled_df = scale_numeric_columns(sample_df, ["Benefit per order"], method="MinMax")
    col = "Benefit per order_MinMax"
    assert np.isclose(scaled_df[col].min(), 0.0)
    assert np.isclose(scaled_df[col].max(), 1.0)

def test_standard_scaling(sample_df):
    scaled_df = scale_numeric_columns(sample_df, ["Sales per customer"], method="Standard")
    col = "Sales per customer_Standard"
    assert np.isclose(scaled_df[col].mean(), 0.0, atol=1e-6)
    assert np.isclose(scaled_df[col].std(ddof=0), 1.0, atol=1e-6)


# === #51 Encoding Tests ===
def test_label_encoding_mapping(sample_df):
    encoders = encode_categorical_columns(sample_df, ["Type"])
    encoded = encoders["Type"]
    assert set(encoded.keys()) == {"Express", "Standard"}
    assert sorted(encoded.values()) == [0, 1]

# === #53 Merge Consistency ===
def test_merge_consistency(sample_df):
    city_sales = sample_df.groupby("Customer City")["Sales per customer"].sum().reset_index()
    merged = sample_df.merge(city_sales, on="Customer City", how="left", suffixes=("", "_Total"))
    assert merged["Sales per customer_Total"].isnull().sum() == 0

# === #56 Report Check ===
def test_known_limitations_documented():
    with open("logs/validation_report.json") as f:
        content = f.read()
    assert "null_values" in content
