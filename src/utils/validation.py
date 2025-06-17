'''src/utils/validation.py'''
import json
import logging
import os
from typing import Any, Dict

import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, StandardScaler

# === Logging Setup ===
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    filename="logs/data_validation.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

# === Utility Functions ===


def detect_outliers_iqr(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Detects outliers using IQR method for a given column."""
    q1 = df[column].quantile(0.25)
    q3 = df[column].quantile(0.75)
    iqr = q3 - q1
    return df[(df[column] < q1 - 1.5 * iqr) | (df[column] > q3 + 1.5 * iqr)]


def write_local_alert(message: str) -> None:
    """Writes anomaly alerts to a local alert log file."""
    alert_path = "logs/anomaly_alerts.log"
    with open(alert_path, "a") as f:
        f.write(message + "\n")
    logger.warning(f"⚠️ Alert written to {alert_path}")


def save_json(data: Dict[str, Any], path: str) -> None:
    """Saves a Python dictionary as a formatted JSON file."""
    with open(path, "w") as f:
        json.dump(data, f, indent=4)


def encode_categorical_columns(
    df: pd.DataFrame, columns: list
) -> Dict[str, Dict[str, int]]:
    """Encodes categorical columns using LabelEncoder and returns the mapping."""
    encoders = {}
    for col in columns:
        le = LabelEncoder()
        df[col + "_enc"] = le.fit_transform(df[col].astype(str))
        encoders[col] = {
            str(cls): int(code)
            for cls, code in zip(le.classes_, le.transform(le.classes_))
        }
    return encoders


def scale_numeric_columns(
    df: pd.DataFrame, columns: list, method: str = "MinMax"
) -> pd.DataFrame:
    """Scales numeric columns using the specified method ('MinMax' or 'Standard')."""
    df_scaled = df.copy()
    if method == "MinMax":
        scaler = MinMaxScaler()
    elif method == "Standard":
        scaler = StandardScaler()
    else:
        raise ValueError("Unsupported scaling method. Use 'MinMax' or 'Standard'.")

    scaled_cols = [col + f"_{method}" for col in columns]
    df_scaled[scaled_cols] = scaler.fit_transform(df[columns])
    return df_scaled
