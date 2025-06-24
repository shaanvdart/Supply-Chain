import sys
import logging
from pathlib import Path
from typing import Dict, Any, Optional
import pandas as pd
import numpy as np
import yaml
import json

# Setup logging
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/data_validation.log"),
        logging.StreamHandler()
    ]
)

class DataValidationPipeline:
    def __init__(self, config_path: str = "configs/config.yaml") -> None:
        self.config_path = config_path
        self.data_path = Path("data/processed/unified_orders.csv")
        self.df: Optional[pd.DataFrame] = None
        self.config: Dict[str, Any] = {}
        self.report: Dict[str, Any] = {}

        self.expected_columns = [
            'order_id', 'order_date', 'customer_id', 'city', 'product_id',
            'product_name', 'category', 'order_qty', 'revenue',
            'delivery_status', 'channel', 'customer_type', 'country'
        ]
        self.numeric_columns = ['order_qty', 'revenue']
        self.datetime_column = 'order_date'

        logger.info("DataValidationPipeline initialized")

    def load_configuration(self):
        try:
            with open(self.config_path, "r") as f:
                self.config = yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning("Config file not found, using default configuration.")
            self.config = {}
        return self.config

    def load_data(self) -> bool:
        if not self.data_path.exists():
            logger.error(f"CSV file not found at: {self.data_path}")
            return False
        self.df = pd.read_csv(self.data_path)
        logger.info(f"Data loaded: {self.df.shape}")
        return True

    def validate_schema(self):
        missing = [col for col in self.expected_columns if col not in self.df.columns]
        extra = [col for col in self.df.columns if col not in self.expected_columns]
        self.report['schema'] = {'missing_columns': missing, 'extra_columns': extra}

    def check_missing(self):
        self.report['missing_values'] = {
            col: {
                'count': int(self.df[col].isna().sum()),
                'percent': round(self.df[col].isna().mean() * 100, 2)
            }
            for col in self.df.columns
        }

    def parse_dates(self):
        try:
            self.df['parsed_order_date'] = pd.to_datetime(self.df[self.datetime_column], errors='coerce')
            success_rate = self.df['parsed_order_date'].notna().mean() * 100
            self.report['datetime_parsing'] = {
                'parsed_count': int(self.df['parsed_order_date'].notna().sum()),
                'success_rate': round(success_rate, 2)
            }
        except Exception as e:
            logger.error(f"Failed to parse dates: {e}")

    def detect_outliers(self):
        outliers_report = {}
        for col in self.numeric_columns:
            series = self.df[col].dropna()
            q1, q3 = series.quantile(0.25), series.quantile(0.75)
            iqr = q3 - q1
            lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            outliers = series[(series < lower) | (series > upper)]
            outliers_report[col] = {
                'iqr': round(iqr, 2),
                'count': int(len(outliers)),
                'percentage': round((len(outliers) / len(series)) * 100, 2),
                'min': round(outliers.min(), 2) if not outliers.empty else None,
                'max': round(outliers.max(), 2) if not outliers.empty else None
            }
        self.report['outliers'] = outliers_report

    def generate_statistics(self):
        stats = {}
        for col in self.numeric_columns:
            if col in self.df.columns:
                stats[col] = {
                    'mean': round(self.df[col].mean(), 2),
                    'median': round(self.df[col].median(), 2),
                    'std': round(self.df[col].std(), 2),
                    'min': round(self.df[col].min(), 2),
                    'max': round(self.df[col].max(), 2),
                    'q25': round(self.df[col].quantile(0.25), 2),
                    'q75': round(self.df[col].quantile(0.75), 2)
                }
        self.report['column_statistics'] = stats

    def save_report(self):
        try:
            Path("logs").mkdir(parents=True, exist_ok=True)
            output_path = "logs/data_validation_report.json"

            # Convert NumPy types to native Python types
            def convert(o):
                if isinstance(o, (np.int64, np.int32)):
                    return int(o)
                if isinstance(o, (np.float64, np.float32)):
                    return float(o)
                if isinstance(o, (np.bool_)):
                    return bool(o)
                return str(o)

            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(self.report, f, indent=2, ensure_ascii=False, default=convert)

            logger.info(f"Validation report saved to {output_path}")

        except Exception as e:
            logger.error(f"Error saving report: {e}")


    def run_pipeline(self) -> bool:
        try:
            logger.info("🚀 Starting Data Validation Pipeline v2.1")
            self.load_configuration()
            if not self.load_data():
                return False
            self.validate_schema()
            self.check_missing()
            self.parse_dates()
            self.detect_outliers()
            self.generate_statistics()
            self.save_report()
            return True
        except Exception as e:
            logger.error(f"Pipeline failed: {e}")
            return False
