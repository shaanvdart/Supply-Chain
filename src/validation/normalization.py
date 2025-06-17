'''src/validation/normalization.py'''
import logging
import pandas as pd
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, StandardScaler
from typing import Dict

logger = logging.getLogger(__name__)

def encode_categorical(df: pd.DataFrame, columns: list) -> Dict[str, Dict[str, int]]:
    """
    Label-encodes given categorical columns and returns mapping.
    """
    mappings = {}
    for col in columns:
        le = LabelEncoder()
        df[col + "_enc"] = le.fit_transform(df[col].astype(str))
        mappings[col] = {
            str(cls): int(code)
            for cls, code in zip(le.classes_, le.transform(le.classes_))
        }
        logger.info(f"Encoded {col} with {len(le.classes_)} classes")
    return mappings

def scale_numeric(df: pd.DataFrame, columns: list, method: str = "MinMax") -> pd.DataFrame:
    """
    Scales numeric columns using MinMax or StandardScaler.
    """
    df_scaled = df.copy()
    if method == "MinMax":
        scaler = MinMaxScaler()
    elif method == "Standard":
        scaler = StandardScaler()
    else:
        raise ValueError("Invalid method: Use 'MinMax' or 'Standard'")

    scaled_cols = [col + f"_{method}" for col in columns]
    df_scaled[scaled_cols] = scaler.fit_transform(df[columns])
    logger.info(f"{method} scaling applied to: {columns}")
    return df_scaled
