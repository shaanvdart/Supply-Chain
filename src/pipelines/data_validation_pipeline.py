'''src/pipelines/data_validation_pipeline.py'''

import logging
import os
import warnings
import pandas as pd
from sklearn.preprocessing import LabelEncoder, MinMaxScaler, StandardScaler
from src.data.preprocess import preprocess_raw_data

from src.utils.constants import CRITICAL_COLS, NUMERIC_COLS, CATEGORICAL_COLS, DATA_PATH, ENCODING
from src.utils.io_utils import detect_outliers_iqr, write_local_alert, save_json
from src.utils.schema_utils import load_schema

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

    # === Schema-driven preprocessing and validation ===
    try:
        df_clean = preprocess_raw_data(df)
        logger.info("Schema-driven preprocessing successful.")
    except ValueError as e:
        logger.error(f"Schema validation error: {e}")
        print(f"❌ Validation error: {e}")
        return

    # Outlier detection and summary
    from src.utils.validation import detect_outliers_iqr, summarize_outliers, remove_outliers_iqr
    outlier_summary = summarize_outliers(df_clean, NUMERIC_COLS)
    for col, n_outliers in outlier_summary.items():
        if n_outliers > 1000:
            warning_msg = f"Outlier alert in '{col}': {n_outliers} rows"
            logger.warning(warning_msg)
            write_local_alert(warning_msg)
            warnings.warn(warning_msg, RuntimeWarning)
        logger.info(f"{col}: {n_outliers} outliers detected.")
    # Optionally, remove outliers for downstream processing
    df_no_outliers = df_clean.copy()
    for col in NUMERIC_COLS:
        df_no_outliers = remove_outliers_iqr(df_no_outliers, col)
    logger.info(f"Data shape after removing outliers: {df_no_outliers.shape}")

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

    # City-level aggregation check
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
        "row_count_before_cleaning": len(df),
        "row_count_after_cleaning": len(df_clean),
        "encoding_columns": list(encoders.keys()),
        "scaling_applied": list(scalers.keys()),
        "schema_path": "configs/schema.yaml",
        "encoding_map_path": "logs/encoding_map.json",
    }
    save_json(validation_summary, "logs/validation_report.json")
    logger.info("Validation pipeline completed")

    # === TYPE CHECK ===
    schema = load_schema('configs/schema.yaml')
    columns_schema = schema['columns']
    mismatches = check_column_types(df, columns_schema)
    if mismatches:
        logger.error(f"Type mismatches found: {mismatches}")
    else:
        logger.info("All column types match schema.")

    # === NULL CHECK ===
    from src.utils.validation import check_required_nulls
    nulls = check_required_nulls(df, columns_schema)
    if nulls:
        logger.error(f"Null values found in required columns: {nulls}")
    else:
        logger.info("No nulls in required columns.")

    print("✅ Validation pipeline complete. Check logs/ for output.")

# Only run if called directly
if __name__ == "__main__":
    run_validation_pipeline()