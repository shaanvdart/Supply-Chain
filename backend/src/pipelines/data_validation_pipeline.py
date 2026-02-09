"""
Data Validation Pipeline for Supply Chain Dataset
Validates data quality, consistency, and completeness
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from datetime import datetime
import logging
import yaml

logger = logging.getLogger(__name__)


class DataValidationPipeline:
    """
    Pipeline for validating supply chain data
    Checks data quality, completeness, and business rule compliance
    """
    
    def __init__(self, config_path: str = "configs/config.yaml"):
        """
        Initialize the validation pipeline
        
        Args:
            config_path: Path to configuration file
        """
        self.config_path = config_path
        self.config = self._load_config()
        self.validation_results = []
        self.errors = []
        self.warnings = []
        
        # Set paths
        self.data_path = Path(self.config.get('data_path', 'data'))
        self.processed_path = self.data_path / 'processed'
        self.raw_path = self.data_path / 'raw'
        
        logger.info(f"Initialized DataValidationPipeline with config: {config_path}")
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file"""
        config_file = Path(self.config_path)
        
        if config_file.exists():
            try:
                with open(config_file, 'r') as f:
                    config = yaml.safe_load(f)
                    logger.info(f"Loaded configuration from {self.config_path}")
                    return config or {}
            except Exception as e:
                logger.warning(f"Could not load config file: {e}, using defaults")
        
        # Default configuration
        return {
            'data_path': 'data',
            'required_columns': [
                'order_id', 'customer_id', 'product_id', 
                'order_date', 'order_qty'
            ],
            'numeric_columns': ['order_qty', 'unit_price', 'revenue'],
            'date_columns': ['order_date', 'delivery_date'],
            'validation_rules': {
                'min_order_qty': 0,
                'max_order_qty': 100000,
                'min_price': 0,
                'max_price': 100000,
                'date_range_years': 5
            }
        }
    
    def run_pipeline(self) -> bool:
        """
        Run complete validation pipeline
        
        Returns:
            True if validation passes, False otherwise
        """
        try:
            logger.info("=" * 60)
            logger.info("Starting Data Validation Pipeline")
            logger.info("=" * 60)
            
            # Step 1: Check file existence
            if not self._validate_file_existence():
                logger.error("File existence validation failed")
                return False
            
            # Step 2: Load data
            df = self._load_data()
            if df is None or df.empty:
                logger.error("Could not load data")
                return False
            
            # Step 3: Validate schema
            if not self._validate_schema(df):
                logger.warning("Schema validation found issues")
            
            # Step 4: Validate data types
            if not self._validate_data_types(df):
                logger.warning("Data type validation found issues")
            
            # Step 5: Validate business rules
            if not self._validate_business_rules(df):
                logger.warning("Business rule validation found issues")
            
            # Step 6: Check data quality
            self._check_data_quality(df)
            
            # Step 7: Generate summary report
            self._generate_summary_report(df)
            
            # Determine overall success
            has_critical_errors = any(
                result.get('severity') == 'critical' 
                for result in self.validation_results
            )
            
            if has_critical_errors:
                logger.error("Validation completed with CRITICAL errors")
                return False
            else:
                logger.info("✅ Validation completed successfully!")
                return True
                
        except Exception as e:
            logger.error(f"Pipeline execution failed: {e}")
            return False
    
    def _validate_file_existence(self) -> bool:
        """Check if required data files exist"""
        logger.info("\n📁 Checking file existence...")
        
        required_files = [
            self.processed_path / "dataset.csv"
        ]
        
        all_exist = True
        for file_path in required_files:
            if file_path.exists():
                logger.info(f"  ✅ Found: {file_path}")
            else:
                logger.warning(f"  ⚠️  Missing: {file_path}")
                # Check raw data as fallback
                raw_file = self.raw_path / "DataCoSupplyChainDataset.csv"
                if raw_file.exists():
                    logger.info(f"  ✅ Found raw data: {raw_file}")
                else:
                    all_exist = False
        
        return all_exist
    
    def _load_data(self) -> Optional[pd.DataFrame]:
        """Load dataset from processed or raw directory"""
        logger.info("\n📊 Loading dataset...")
        
        # Try processed data first
        processed_file = self.processed_path / "dataset.csv"
        if processed_file.exists():
            try:
                df = pd.read_csv(processed_file, low_memory=False)
                logger.info(f"  ✅ Loaded processed data: {df.shape}")
                return df
            except Exception as e:
                logger.error(f"  ❌ Error loading processed data: {e}")
        
        # Fallback to raw data
        raw_file = self.raw_path / "DataCoSupplyChainDataset.csv"
        if raw_file.exists():
            try:
                df = pd.read_csv(raw_file, encoding='ISO-8859-1', low_memory=False)
                logger.info(f"  ✅ Loaded raw data: {df.shape}")
                return df
            except Exception as e:
                logger.error(f"  ❌ Error loading raw data: {e}")
        
        logger.error("  ❌ No data file found")
        return None
    
    def _validate_schema(self, df: pd.DataFrame) -> bool:
        """Validate dataset schema"""
        logger.info("\n🔍 Validating schema...")
        
        required_cols = self.config.get('required_columns', [])
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            logger.warning(f"  ⚠️  Missing required columns: {missing_cols}")
            self.warnings.append(f"Missing columns: {missing_cols}")
            
            # Check for alternative column names
            for missing_col in missing_cols:
                alternatives = self._find_similar_columns(df, missing_col)
                if alternatives:
                    logger.info(f"    💡 Possible alternatives for '{missing_col}': {alternatives}")
            
            return False
        else:
            logger.info(f"  ✅ All required columns present: {required_cols}")
            return True
    
    def _find_similar_columns(self, df: pd.DataFrame, target: str) -> List[str]:
        """Find columns with similar names"""
        target_lower = target.lower()
        similar = []
        
        for col in df.columns:
            col_lower = col.lower()
            if target_lower in col_lower or col_lower in target_lower:
                similar.append(col)
        
        return similar
    
    def _validate_data_types(self, df: pd.DataFrame) -> bool:
        """Validate data types of columns"""
        logger.info("\n🔢 Validating data types...")
        
        all_valid = True
        
        # Check numeric columns
        numeric_cols = self.config.get('numeric_columns', [])
        for col in numeric_cols:
            if col in df.columns:
                if not pd.api.types.is_numeric_dtype(df[col]):
                    # Try to convert
                    try:
                        df[col] = pd.to_numeric(df[col], errors='coerce')
                        null_count = df[col].isna().sum()
                        logger.warning(f"  ⚠️  Converted {col} to numeric ({null_count} nulls created)")
                        all_valid = False
                    except:
                        logger.error(f"  ❌ Cannot convert {col} to numeric")
                        all_valid = False
                else:
                    logger.info(f"  ✅ {col} is numeric")
        
        # Check date columns
        date_cols = self.config.get('date_columns', [])
        for col in date_cols:
            if col in df.columns:
                if not pd.api.types.is_datetime64_any_dtype(df[col]):
                    try:
                        df[col] = pd.to_datetime(df[col], errors='coerce')
                        null_count = df[col].isna().sum()
                        logger.warning(f"  ⚠️  Converted {col} to datetime ({null_count} nulls created)")
                        all_valid = False
                    except:
                        logger.error(f"  ❌ Cannot convert {col} to datetime")
                        all_valid = False
                else:
                    logger.info(f"  ✅ {col} is datetime")
        
        return all_valid
    
    def _validate_business_rules(self, df: pd.DataFrame) -> bool:
        """Validate business rules"""
        logger.info("\n📋 Validating business rules...")
        
        rules = self.config.get('validation_rules', {})
        all_valid = True
        
        # Check order quantity range
        if 'order_qty' in df.columns:
            min_qty = rules.get('min_order_qty', 0)
            max_qty = rules.get('max_order_qty', 100000)
            
            invalid_qty = df[(df['order_qty'] < min_qty) | (df['order_qty'] > max_qty)]
            if len(invalid_qty) > 0:
                logger.warning(f"  ⚠️  {len(invalid_qty)} orders with invalid quantity")
                all_valid = False
            else:
                logger.info(f"  ✅ All order quantities within valid range")
        
        # Check price range
        price_cols = ['unit_price', 'price']
        for price_col in price_cols:
            if price_col in df.columns:
                min_price = rules.get('min_price', 0)
                max_price = rules.get('max_price', 100000)
                
                invalid_price = df[(df[price_col] < min_price) | (df[price_col] > max_price)]
                if len(invalid_price) > 0:
                    logger.warning(f"  ⚠️  {len(invalid_price)} records with invalid {price_col}")
                    all_valid = False
                else:
                    logger.info(f"  ✅ All {price_col} values within valid range")
        
        return all_valid
    
    def _check_data_quality(self, df: pd.DataFrame):
        """Check data quality metrics"""
        logger.info("\n✨ Checking data quality...")
        
        # Check for missing values
        missing_summary = df.isna().sum()
        missing_pct = (missing_summary / len(df) * 100).round(2)
        
        cols_with_missing = missing_summary[missing_summary > 0]
        if len(cols_with_missing) > 0:
            logger.info("  Columns with missing values:")
            for col, count in cols_with_missing.items():
                pct = missing_pct[col]
                logger.info(f"    - {col}: {count} ({pct}%)")
        else:
            logger.info("  ✅ No missing values detected")
        
        # Check for duplicates
        duplicates = df.duplicated().sum()
        if duplicates > 0:
            logger.warning(f"  ⚠️  {duplicates} duplicate rows found")
        else:
            logger.info("  ✅ No duplicate rows")
        
        # Check for outliers in numeric columns
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            q1 = df[col].quantile(0.25)
            q3 = df[col].quantile(0.75)
            iqr = q3 - q1
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr
            
            outliers = df[(df[col] < lower_bound) | (df[col] > upper_bound)]
            if len(outliers) > 0:
                outlier_pct = (len(outliers) / len(df) * 100)
                if outlier_pct > 5:
                    logger.warning(f"  ⚠️  {col}: {len(outliers)} outliers ({outlier_pct:.2f}%)")
    
    def _generate_summary_report(self, df: pd.DataFrame):
        """Generate summary validation report"""
        logger.info("\n" + "=" * 60)
        logger.info("📊 VALIDATION SUMMARY REPORT")
        logger.info("=" * 60)
        
        logger.info(f"Dataset Shape: {df.shape}")
        logger.info(f"Total Rows: {len(df):,}")
        logger.info(f"Total Columns: {len(df.columns)}")
        logger.info(f"Memory Usage: {df.memory_usage(deep=True).sum() / 1024**2:.2f} MB")
        
        logger.info(f"\nValidation Results:")
        logger.info(f"  Errors: {len(self.errors)}")
        logger.info(f"  Warnings: {len(self.warnings)}")
        
        if self.errors:
            logger.info("\n❌ Errors:")
            for error in self.errors:
                logger.info(f"  - {error}")
        
        if self.warnings:
            logger.info("\n⚠️  Warnings:")
            for warning in self.warnings:
                logger.info(f"  - {warning}")
        
        logger.info("\n" + "=" * 60)
