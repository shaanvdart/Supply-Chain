'''src/pipelines/data_validation.py'''
import logging
import os
import warnings
import pandas as pd
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, StandardScaler

from src.utils.constants import CRITICAL_COLS, NUMERIC_COLS, CATEGORICAL_COLS, DATA_PATH, ENCODING
from src.utils.io_utils import detect_outliers_iqr, write_local_alert, save_json

# === Logging Setup ===
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    filename="logs/data_validation.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)

def run_validation_pipeline():
    DATA_PATH = "data/raw/DataCoSupplyChainDataset.csv"
    df = pd.read_csv(DATA_PATH, encoding=ENCODING)
    


    # Validation
    missing_cols = [col for col in CRITICAL_COLS if col not in df.columns]
    if missing_cols:
        logger.error(f"Missing critical columns: {missing_cols}")
    else:
        logger.info("All critical columns are present")

    nulls = df[CRITICAL_COLS].isnull().sum()
    dups = df.duplicated().sum()
    logger.info(f"Nulls:\n{nulls}\nDuplicates: {dups}")

    try:
        df["Parsed Date"] = pd.to_datetime(df["order date (DateOrders)"], errors="raise")
        logger.info("Dates parsed successfully")
    except Exception as e:
        logger.error(f"Date parsing error: {e}")

    # Outliers
    for col in ["Benefit per order", "Sales per customer"]:
        outliers = detect_outliers_iqr(df, col)
        if len(outliers) > 1000:
            warning_msg = f"Outlier alert in '{col}': {len(outliers)} rows"
            logger.warning(warning_msg)
            write_local_alert(warning_msg)
            warnings.warn(warning_msg, RuntimeWarning)

    # Schema definition
    schema = {
        col: (
            "int" if "shipping" in col or "Id" in col or col == "Late_delivery_risk"
            else "float" if col in ["Benefit per order", "Sales per customer"]
            else "category"
        )
        for col in CRITICAL_COLS if col != "order date (DateOrders)"
    }
    schema["Parsed Date"] = "datetime"
    save_json(schema, "logs/schema_definition.json")

    # Clean data
    row_count_before = len(df)
    df_clean = df.drop_duplicates().dropna(subset=CRITICAL_COLS)
    row_count_after = len(df_clean)
    logger.info(f"Row count before: {row_count_before}, after: {row_count_after}")

    # Encoding
    encoders = {}
    for col in CATEGORICAL_COLS:
        le = LabelEncoder()
        df_clean[col + "_enc"] = le.fit_transform(df_clean[col])
        encoders[col] = {str(k): int(v) for k, v in zip(le.classes_, le.transform(le.classes_))}
    save_json(encoders, "logs/encoding_map.json")

    # Scaling
    scalers = {"MinMax": MinMaxScaler(), "Standard": StandardScaler()}
    scaled_dfs = {}
    for scaler_name, scaler in scalers.items():
        df_scaled = df_clean.copy()
        scaled_cols = [col + f"_{scaler_name}" for col in NUMERIC_COLS]
        df_scaled[scaled_cols] = scaler.fit_transform(df_clean[NUMERIC_COLS])
        scaled_dfs[scaler_name] = df_scaled
        logger.info(f"{scaler_name} scaling complete")

    # Join check
    city_group = df_clean.groupby("Customer City")["Sales per customer"].sum().reset_index()
    if city_group["Customer City"].isnull().sum() == 0:
        logger.info("City-level sales aggregation successful")

    # Reconciliation
    for scaler_name, df_scaled in scaled_dfs.items():
        for col in NUMERIC_COLS:
            before_sum = df_clean[col].sum()
            after_sum = df_scaled[col + f"_{scaler_name}"].sum()
            logger.info(f"{col} [{scaler_name}] before={before_sum:.2f}, after={after_sum:.2f}")

    # Summary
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
    logger.info("Validation pipeline completed")
    print("✅ Validation pipeline complete. Check logs/ for output.")

# Only run if called directly
if __name__ == "__main__":
    run_validation_pipeline()
