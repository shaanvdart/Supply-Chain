import json
import logging
import os
import warnings
from typing import Any, Dict

import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, StandardScaler

# === Logging Configuration ===
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    filename="logs/data_validation.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)


# === Utility Functions ===
def detect_outliers_iqr(df: pd.DataFrame, column: str) -> pd.DataFrame:
    q1 = df[column].quantile(0.25)
    q3 = df[column].quantile(0.75)
    iqr = q3 - q1
    return df[(df[column] < q1 - 1.5 * iqr) | (df[column] > q3 + 1.5 * iqr)]


def save_json(data: Dict[str, Any], path: str) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=4)


def write_local_alert(message: str) -> None:
    """Writes anomaly alerts to a local alert log file."""
    alert_path = "logs/anomaly_alerts.log"
    with open(alert_path, "a") as f:
        f.write(message + "\n")
    logger.warning(f"⚠️ Alert written to {alert_path}")


# === Constants ===
DATA_PATH = "DataCoSupplyChainDataset.csv"
ENCODING = "ISO-8859-1"
CATEGORICAL_COLS = ["Type", "Delivery Status", "Category Name", "Customer City"]
NUMERIC_COLS = ["Benefit per order", "Sales per customer"]

# === Load actual dataset ===
df = pd.read_csv(DATA_PATH, encoding=ENCODING).dropna(
    subset=NUMERIC_COLS + CATEGORICAL_COLS
)

CRITICAL_COLS = [
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    "Benefit per order",
    "Sales per customer",
    "Delivery Status",
    "Late_delivery_risk",
    "Category Id",
    "Category Name",
    "Type",
    "Customer City",
    "order date (DateOrders)",
]
NUMERIC_COLS = [
    "Days for shipping (real)",
    "Days for shipment (scheduled)",
    "Benefit per order",
    "Sales per customer",
]
CATEGORICAL_COLS = ["Type", "Delivery Status", "Category Name", "Customer City"]

# === Load Dataset ===
df = pd.read_csv(DATA_PATH, encoding=ENCODING)
logger.info("Dataset loaded successfully")

# === Validation Checks ===
missing_cols = [col for col in CRITICAL_COLS if col not in df.columns]
if missing_cols:
    logger.error(f"Missing critical columns: {missing_cols}")
else:
    logger.info("All critical columns are present")

nulls = df[CRITICAL_COLS].isnull().sum()
logger.info(f"Null values:\n{nulls}")

dups = df.duplicated().sum()
logger.info(f"Duplicate rows: {dups}")

try:
    df["Parsed Date"] = pd.to_datetime(df["order date (DateOrders)"], errors="raise")
    logger.info("Dates parsed successfully")
except Exception as e:
    logger.error(f"Date parsing error: {e}")

# === Outlier Alerts with Logger + Local Alert + Warning ===
for col in ["Benefit per order", "Sales per customer"]:
    outliers = detect_outliers_iqr(df, col)
    if len(outliers) > 1000:
        warning_msg = f"Outlier alert in '{col}': {len(outliers)} rows"
        logger.warning(warning_msg)
        write_local_alert(warning_msg)
        warnings.warn(warning_msg, RuntimeWarning)

# === Schema Definition ===
schema = {
    col: (
        "int"
        if "shipping" in col or "Id" in col or col == "Late_delivery_risk"
        else (
            "float"
            if col in ["Benefit per order", "Sales per customer"]
            else "category"
        )
    )
    for col in CRITICAL_COLS
    if col != "order date (DateOrders)"
}
schema["Parsed Date"] = "datetime"
save_json(schema, "logs/schema_definition.json")

# === Clean Data ===
row_count_before = len(df)
df_clean = df.drop_duplicates().dropna(subset=CRITICAL_COLS)
row_count_after = len(df_clean)
logger.info(
    f"Row count before clean: {row_count_before}, after clean: {row_count_after}"
)

# === Encoding ===
encoders = {}
for col in CATEGORICAL_COLS:
    le = LabelEncoder()
    df_clean[col + "_enc"] = le.fit_transform(df_clean[col])
    encoders[col] = {
        str(k): int(v) for k, v in zip(le.classes_, le.transform(le.classes_))
    }
save_json(encoders, "logs/encoding_map.json")

# === Scaling ===
scalers = {"MinMax": MinMaxScaler(), "Standard": StandardScaler()}
scaled_dfs = {}

for scaler_name, scaler in scalers.items():
    df_scaled = df_clean.copy()
    scaled_cols = [col + f"_{scaler_name}" for col in NUMERIC_COLS]
    df_scaled[scaled_cols] = scaler.fit_transform(df_clean[NUMERIC_COLS])
    scaled_dfs[scaler_name] = df_scaled
    logger.info(f"{scaler_name} scaling complete")

# === Simulated Join Check ===
city_group = df_clean.groupby("Customer City")["Sales per customer"].sum().reset_index()
if city_group["Customer City"].isnull().sum() == 0:
    logger.info("City-level sales aggregation successful")

# === Reconciliation Checks ===
for scaler_name, df_scaled in scaled_dfs.items():
    for col in NUMERIC_COLS:
        before_sum = df_clean[col].sum()
        after_sum = df_scaled[col + f"_{scaler_name}"].sum()
        logger.info(
            f"Reconciliation for '{col}' [{scaler_name}]: before={before_sum:.2f}, after={after_sum:.2f}"
        )

# === Validation Report ===
validation_summary = {
    "missing_columns": missing_cols,
    "null_values": nulls.to_dict(),
    "duplicates": int(dups),
    "date_parsed": "success" if "Parsed Date" in df.columns else "fail",
    "encoding_columns": list(encoders.keys()),
    "scaling_applied": list(scalers.keys()),
    "row_count_before_cleaning": row_count_before,
    "row_count_after_cleaning": row_count_after,
    "schema_path": "logs/schema_definition.json",
    "encoding_map_path": "logs/encoding_map.json",
}
save_json(validation_summary, "logs/validation_report.json")

logger.info("Full validation pipeline executed.")
print("Validation pipeline complete. Check the logs/ directory for outputs.")
