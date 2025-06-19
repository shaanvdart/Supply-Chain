import yaml
import logging
from src.data.load_data import load_raw_data
from src.data.preprocess import (
    drop_missing_and_duplicates,
    parse_dates,
    enforce_column_types,
)
from src.validation.schema_check import check_missing_columns, summarize_nulls
from src.validation.anomalies import detect_outliers_iqr
from src.validation.normalization import encode_categorical, scale_numeric
from src.utils.io_utils import save_json, write_local_alert
from src.utils.constants import (
    DATA_PATH,
    CRITICAL_COLS,
    NUMERIC_COLS,
    CATEGORICAL_COLS,
    ENCODING,
)

# Setup logging
logging.basicConfig(
    filename="logs/data_validation.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

def load_config(path: str):
    with open(path, "r") as file:
        return yaml.safe_load(file)

def run_full_pipeline():
    logging.info("📦 Starting data validation pipeline...")

    # Load config
    config = load_config("configs/config.yaml")
    logging.info("Config loaded.")

    # Step 1: Load data
    df = load_raw_data(DATA_PATH, ENCODING)
    logging.info(f"Raw data loaded: {df.shape}")

    # Step 2: Preprocess
    missing_cols = [col for col in CRITICAL_COLS if col not in df.columns]
    if missing_cols:
        logging.error(f"Missing required columns in raw data: {missing_cols}")
        raise ValueError(f"Missing required columns: {missing_cols}")
    
    ESSENTIAL_COLS = ["Benefit per order", "Sales per customer", "Category Name", "Customer City"]
    df = drop_missing_and_duplicates(df, ESSENTIAL_COLS)
    logging.info(f"Rows remaining after cleaning: {df.shape}")

    if df.empty:
        logging.error("❌ All rows removed after cleaning. Check ESSENTIAL_COLS or raw data.")
        print("❌ Pipeline aborted: No data remaining after cleaning.")
        return

    logging.info(f"Rows remaining after cleaning: {df.shape}")

    if df.empty:
        logging.error("❌ All rows removed after cleaning. Check your data or cleaning logic.")
        print("❌ Pipeline aborted: No data remaining after cleaning.")
        return

    df = parse_dates(df, "order date (DateOrders)", new_col="Parsed Date")
    schema = {
        col: (
            "int" if "shipping" in col or "Id" in col or col == "Late_delivery_risk"
            else "float" if col in NUMERIC_COLS
            else "category"
        )
        for col in CRITICAL_COLS
    }
    schema["Parsed Date"] = "datetime"
    df = enforce_column_types(df, schema)
    logging.info("Preprocessing done.")

    # Step 3: Schema checks
    missing = check_missing_columns(df, CRITICAL_COLS)
    null_summary = summarize_nulls(df, CRITICAL_COLS)
    logging.info(f"Null value summary: {null_summary}")
    

    missing_numeric_cols = [col for col in NUMERIC_COLS if col not in df.columns]
    empty_numeric_cols = [col for col in NUMERIC_COLS if col in df.columns and df[col].isna().all()]
    logging.info(f"Missing numeric columns: {missing_numeric_cols}")
    logging.info(f"Empty numeric columns (all NaN): {empty_numeric_cols}")

    # Step 4: Outlier detection
    outlier_summary = {}
    for col in ["Benefit per order", "Sales per customer"]:
        if col in df.columns:
            outliers = detect_outliers_iqr(df, col)
            outlier_summary[col] = len(outliers)
            if len(outliers) > 1000:
                msg = f"Outlier alert: {len(outliers)} rows in '{col}'"
                logging.warning(msg)
                write_local_alert(msg)

    # Step 5: Encoding + Scaling
    enc_map = {}
    if not df.empty:
        for col in CATEGORICAL_COLS:
            if col in df.columns:
                enc_map[col] = encode_categorical(df, [col])
                logging.info(f"Encoded {col} with {len(enc_map[col]) if enc_map[col] else 0} classes")

    valid_numeric_cols = [col for col in NUMERIC_COLS if col in df.columns and df[col].notna().sum() > 0]
    if len(valid_numeric_cols) == 0:
        logging.warning("⚠️ No valid numeric columns with data. Skipping scaling step.")
        df_scaled = df.copy()
    else:
        df_scaled = scale_numeric(df, valid_numeric_cols, method="MinMax")

    logging.info("Encoding and scaling done.")

    # Step 6: Save summary report
    report = {
        "missing_columns": missing,
        "null_summary": null_summary,
        "outliers_detected": outlier_summary,
        "row_count": len(df),
        "encoding_map": enc_map,
        "scaling_method": "MinMax" if valid_numeric_cols else "None",
    }
    save_json(report, "logs/final_validation_report.json")
    logging.info("Final report saved to logs/final_validation_report.json")

    print(" Pipeline complete. Check 'logs/' for detailed output.")

if __name__ == "__main__":
    run_full_pipeline()
