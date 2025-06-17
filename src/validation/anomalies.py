'''src/validation/anomalies.py'''
import logging
import warnings
import pandas as pd

logger = logging.getLogger(__name__)

def detect_outliers_iqr(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """
    Detects outliers using the IQR method.
    """
    q1 = df[column].quantile(0.25)
    q3 = df[column].quantile(0.75)
    iqr = q3 - q1
    return df[(df[column] < q1 - 1.5 * iqr) | (df[column] > q3 + 1.5 * iqr)]

def alert_if_excess_outliers(df: pd.DataFrame, column: str, threshold: int = 1000):
    """
    Logs and raises warning if outlier count exceeds threshold.
    """
    outliers = detect_outliers_iqr(df, column)
    count = len(outliers)
    if count > threshold:
        message = f"⚠️ Outlier alert in '{column}': {count} rows"
        logger.warning(message)
        with open("logs/anomaly_alerts.log", "a") as f:
            f.write(message + "\n")
        warnings.warn(message, RuntimeWarning)
