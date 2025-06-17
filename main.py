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
    df = drop_missing_and_duplicates(df, CRITICAL_COLS)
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

    # Step 4: Outlier detection
    outlier_summary = {}
    for col in ["Benefit per order", "Sales per customer"]:
        outliers = detect_outliers_iqr(df, col)
        outlier_summary[col] = len(outliers)
        if len(outliers) > 1000:
            msg = f"Outlier alert: {len(outliers)} rows in '{col}'"
            logging.warning(msg)
            write_local_alert(msg)

    # Step 5: Encoding + Scaling
    enc_map = encode_categorical(df, CATEGORICAL_COLS)
    df_scaled = scale_numeric(df, NUMERIC_COLS, method="MinMax")
    logging.info("Encoding and scaling done.")

    # Step 6: Save summary report
    report = {
        "missing_columns": missing,
        "null_summary": null_summary,
        "outliers_detected": outlier_summary,
        "row_count": len(df),
        "encoding_map": enc_map,
        "scaling_method": "MinMax",
    }
    save_json(report, "logs/final_validation_report.json")
    logging.info("Final report saved to logs/final_validation_report.json")

    print("Pipeline complete. Check 'logs/' for detailed output.")

if __name__ == "__main__":
    run_full_pipeline()
