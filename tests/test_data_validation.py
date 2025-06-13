import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, StandardScaler

# === Constants ===
DATA_PATH = "DataCoSupplyChainDataset.csv"
ENCODING = "ISO-8859-1"
CATEGORICAL_COLS = ["Type", "Delivery Status", "Category Name", "Customer City"]
NUMERIC_COLS = ["Benefit per order", "Sales per customer"]

# === Load actual dataset ===
df = pd.read_csv(DATA_PATH, encoding=ENCODING).dropna(
    subset=NUMERIC_COLS + CATEGORICAL_COLS
)


# === #50 Unit tests for normalization ===
def test_minmax_scaling():
    scaler = MinMaxScaler()
    scaled = scaler.fit_transform(df[["Benefit per order"]])
    assert np.isclose(scaled.min(), 0.0)
    assert np.isclose(scaled.max(), 1.0)


def test_standard_scaling():
    scaler = StandardScaler()
    scaled = scaler.fit_transform(df[["Sales per customer"]])
    mean = np.mean(scaled)
    std = np.std(scaled)
    assert np.isclose(mean, 0.0, atol=1e-6)
    assert np.isclose(std, 1.0, atol=1e-6)


# === #51 Categorical encoding consistency ===
def test_label_encoding_mapping():
    for col in CATEGORICAL_COLS:
        le = LabelEncoder()
        df_clean = df[df[col].notnull()]
        encoded = le.fit_transform(df_clean[col])
        decoded = le.inverse_transform(encoded)
        assert np.array_equal(df_clean[col].values, decoded)


# === #53 Join check (simulate calendar or sales merge) ===
def test_merge_consistency():
    df_city_sales = (
        df.groupby("Customer City")["Sales per customer"].sum().reset_index()
    )
    merged = df.merge(
        df_city_sales, on="Customer City", how="left", suffixes=("", "_Total")
    )
    assert merged["Sales per customer_Total"].isnull().sum() == 0


# === #56 Validation report existence ===
def test_known_limitations_documented():
    with open("logs/validation_report.json") as f:
        report = f.read()
    assert "null_values" in report
