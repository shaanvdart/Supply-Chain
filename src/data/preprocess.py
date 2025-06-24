'''src/data/preprocess_data.py'''

import logging
from typing import Dict, List, Optional, Union, Any
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


def drop_missing_and_duplicates(
    df: pd.DataFrame, 
    essential_columns: List[str],
    missing_threshold: float = 0.5,
    keep_duplicates: str = 'first'
) -> pd.DataFrame:
    """
    Remove rows with excessive missing values and duplicates.
    
    Args:
        df: Input DataFrame
        essential_columns: Columns that should not be entirely missing
        missing_threshold: Maximum fraction of missing values allowed per row
        keep_duplicates: Which duplicate to keep ('first', 'last', False for all)
        
    Returns:
        Cleaned DataFrame
    """
    initial_shape = df.shape
    df_cleaned = df.copy()
    
    # Remove rows where essential columns are ALL missing
    available_essential = [col for col in essential_columns if col in df.columns]
    if available_essential:
        essential_missing_mask = df_cleaned[available_essential].isnull().all(axis=1)
        rows_with_all_essential_missing = essential_missing_mask.sum()
        
        if rows_with_all_essential_missing > 0:
            df_cleaned = df_cleaned[~essential_missing_mask]
            logger.info(f"Removed {rows_with_all_essential_missing} rows with all essential columns missing")
    
    # Remove rows with too many missing values overall
    missing_fraction = df_cleaned.isnull().sum(axis=1) / len(df_cleaned.columns)
    high_missing_mask = missing_fraction > missing_threshold
    rows_with_high_missing = high_missing_mask.sum()
    
    if rows_with_high_missing > 0:
        df_cleaned = df_cleaned[~high_missing_mask]
        logger.info(f"Removed {rows_with_high_missing} rows with >{missing_threshold:.1%} missing values")
    
    # Remove duplicates
    if keep_duplicates != False:
        duplicate_count = df_cleaned.duplicated().sum()
        if duplicate_count > 0:
            df_cleaned = df_cleaned.drop_duplicates(keep=keep_duplicates)
            logger.info(f"Removed {duplicate_count} duplicate rows (kept '{keep_duplicates}')")
    
    final_shape = df_cleaned.shape
    logger.info(f"Data cleaning completed: {initial_shape} -> {final_shape}")
    
    return df_cleaned


def parse_datetime_columns(
    df: pd.DataFrame, 
    datetime_columns: List[str],
    date_formats: Optional[List[str]] = None
) -> pd.DataFrame:
    """
    Parse datetime columns with robust error handling for mixed formats.
    
    Args:
        df: Input DataFrame
        datetime_columns: List of column names to parse as datetime
        date_formats: Optional list of specific formats to try
        
    Returns:
        DataFrame with parsed datetime columns
    """
    df_processed = df.copy()
    
    # Default date formats to try
    if date_formats is None:
        date_formats = [
            '%Y-%m-%d',
            '%Y-%m-%d %H:%M:%S',
            '%m/%d/%Y',
            '%m/%d/%Y %H:%M:%S',
            '%d/%m/%Y',
            '%d/%m/%Y %H:%M:%S'
        ]
    
    for col in datetime_columns:
        if col not in df.columns:
            logger.warning(f"Column '{col}' not found, skipping datetime parsing")
            continue
            
        original_col = col
        parsed_col = f"parsed_{col}"
        
        try:
            # Log sample values for debugging
            sample_values = df_processed[col].dropna().head(5).tolist()
            logger.info(f"Sample {col} values: {sample_values}")
            
            # Try pandas' automatic parsing first (recommended approach for newer pandas)
            try:
                df_processed[parsed_col] = pd.to_datetime(
                    df_processed[col], 
                    errors='coerce'
                )
                success_rate = df_processed[parsed_col].notna().mean()
                logger.info(f"Automatic parsing success rate for {col}: {success_rate:.1%}")
                
            except Exception as e:
                logger.warning(f"Automatic parsing failed for {col}: {e}")
                df_processed[parsed_col] = pd.NaT
                success_rate = 0.0
            
            # Try specific formats if automatic parsing has low success rate
            if success_rate < 0.9:
                best_success_rate = success_rate
                best_parsed = df_processed[parsed_col].copy()
                
                for date_format in date_formats:
                    try:
                        temp_parsed = pd.to_datetime(
                            df_processed[col], 
                            format=date_format,
                            errors='coerce'
                        )
                        temp_success_rate = temp_parsed.notna().mean()
                        
                        if temp_success_rate > best_success_rate:
                            best_success_rate = temp_success_rate
                            best_parsed = temp_parsed
                            logger.info(f"Better parsing with format '{date_format}': {temp_success_rate:.1%}")
                            
                    except Exception:
                        continue
                
                df_processed[parsed_col] = best_parsed
                success_rate = best_success_rate
            
            # Calculate final statistics
            successful_parses = df_processed[parsed_col].notna().sum()
            failed_parses = df_processed[parsed_col].isna().sum()
            
            logger.info(
                f"Datetime parsing completed for {col}: {successful_parses} successful, "
                f"{failed_parses} failed ({failed_parses/len(df_processed)*100:.1f}%)"
            )
            
            # Log examples of failed parsing if any
            if failed_parses > 0:
                failed_examples = (
                    df_processed[df_processed[parsed_col].isna()][col]
                    .dropna()
                    .head(3)
                    .tolist()
                )
                if failed_examples:
                    logger.warning(f"Failed datetime examples for {col}: {failed_examples}")
                
        except Exception as e:
            logger.error(f"Datetime parsing failed for column {col}: {e}")
            df_processed[f"parsed_{col}"] = pd.NaT
    
    return df_processed


def enforce_column_types(
    df: pd.DataFrame, 
    schema_mapping: Dict[str, str]
) -> pd.DataFrame:
    """
    Enforce proper data types for columns based on schema mapping.
    
    Args:
        df: Input DataFrame
        schema_mapping: Dictionary mapping column names to desired types
                       ('int', 'float', 'str', 'category', 'datetime', 'bool')
        
    Returns:
        DataFrame with enforced types
    """
    df_typed = df.copy()
    
    for column, target_type in schema_mapping.items():
        if column not in df.columns:
            logger.warning(f"Column '{column}' not found, skipping type enforcement")
            continue
            
        try:
            original_type = df_typed[column].dtype
            
            if target_type.lower() in ['int', 'integer']:
                # Handle potential float to int conversion
                df_typed[column] = pd.to_numeric(df_typed[column], errors='coerce')
                df_typed[column] = df_typed[column].astype('Int64')  # Nullable integer
                
            elif target_type.lower() in ['float', 'numeric']:
                df_typed[column] = pd.to_numeric(df_typed[column], errors='coerce')
                
            elif target_type.lower() in ['str', 'string', 'object']:
                df_typed[column] = df_typed[column].astype('string')
                
            elif target_type.lower() == 'category':
                df_typed[column] = df_typed[column].astype('category')
                
            elif target_type.lower() in ['datetime', 'datetime64']:
                if not pd.api.types.is_datetime64_any_dtype(df_typed[column]):
                    df_typed[column] = pd.to_datetime(df_typed[column], errors='coerce')
                    
            elif target_type.lower() in ['bool', 'boolean']:
                df_typed[column] = df_typed[column].astype('boolean')
                
            else:
                logger.warning(f"Unknown target type '{target_type}' for column '{column}'")
                continue
                
            logger.info(f"Type conversion: {column} {original_type} -> {df_typed[column].dtype}")
            
        except Exception as e:
            logger.error(f"Failed to convert {column} to {target_type}: {e}")
            continue
    
    return df_typed


def handle_missing_values(
    df: pd.DataFrame,
    numeric_strategy: str = 'median',
    categorical_strategy: str = 'mode',
    custom_fill_values: Optional[Dict[str, Any]] = None
) -> pd.DataFrame:
    """
    Handle missing values using different strategies.
    
    Args:
        df: Input DataFrame
        numeric_strategy: Strategy for numeric columns ('mean', 'median', 'mode', 'zero')
        categorical_strategy: Strategy for categorical columns ('mode', 'unknown')
        custom_fill_values: Dictionary of custom fill values for specific columns
        
    Returns:
        DataFrame with missing values handled
    """
    df_filled = df.copy()
    
    if custom_fill_values is None:
        custom_fill_values = {}
    
    for column in df.columns:
        if column in custom_fill_values:
            # Use custom fill value
            fill_value = custom_fill_values[column]
            df_filled[column] = df_filled[column].fillna(fill_value)
            logger.info(f"Filled {column} missing values with custom value: {fill_value}")
            
        elif pd.api.types.is_numeric_dtype(df[column]):
            # Handle numeric columns
            if numeric_strategy == 'mean':
                fill_value = df_filled[column].mean()
            elif numeric_strategy == 'median':
                fill_value = df_filled[column].median()
            elif numeric_strategy == 'mode':
                fill_value = df_filled[column].mode().iloc[0] if not df_filled[column].mode().empty else 0
            elif numeric_strategy == 'zero':
                fill_value = 0
            else:
                logger.warning(f"Unknown numeric strategy: {numeric_strategy}")
                continue
                
            missing_count = df_filled[column].isnull().sum()
            if missing_count > 0:
                df_filled[column] = df_filled[column].fillna(fill_value)
                logger.info(f"Filled {missing_count} missing values in {column} with {numeric_strategy}: {fill_value}")
                
        else:
            # Handle categorical/string columns
            if categorical_strategy == 'mode':
                mode_values = df_filled[column].mode()
                fill_value = mode_values.iloc[0] if not mode_values.empty else 'Unknown'
            elif categorical_strategy == 'unknown':
                fill_value = 'Unknown'
            else:
                logger.warning(f"Unknown categorical strategy: {categorical_strategy}")
                continue
                
            missing_count = df_filled[column].isnull().sum()
            if missing_count > 0:
                df_filled[column] = df_filled[column].fillna(fill_value)
                logger.info(f"Filled {missing_count} missing values in {column} with: {fill_value}")
    
    return df_filled


def create_preprocessing_schema(
    df: pd.DataFrame,
    numeric_columns: List[str],
    categorical_columns: List[str],
    datetime_columns: List[str],
    id_columns: Optional[List[str]] = None
) -> Dict[str, str]:
    """
    Create a schema mapping for type enforcement based on column categorization.
    
    Args:
        df: Input DataFrame
        numeric_columns: List of numeric column names
        categorical_columns: List of categorical column names  
        datetime_columns: List of datetime column names
        id_columns: Optional list of ID column names
        
    Returns:
        Dictionary mapping column names to target types
    """
    schema_mapping = {}
    
    # Map numeric columns
    for col in numeric_columns:
        if col in df.columns:
            schema_mapping[col] = 'float'
    
    # Map categorical columns
    for col in categorical_columns:
        if col in df.columns:
            schema_mapping[col] = 'category'
    
    # Map datetime columns (use parsed versions if they exist)
    for col in datetime_columns:
        if col in df.columns:
            schema_mapping[col] = 'datetime'
        parsed_col = f"parsed_{col}"
        if parsed_col in df.columns:
            schema_mapping[parsed_col] = 'datetime'
    
    # Map ID columns
    if id_columns:
        for col in id_columns:
            if col in df.columns:
                schema_mapping[col] = 'str'
    
    # Auto-detect ID columns if not provided
    if not id_columns:
        for col in df.columns:
            if 'id' in col.lower():
                schema_mapping[col] = 'str'
    
    logger.info(f"Created preprocessing schema with {len(schema_mapping)} column mappings")
    return schema_mapping

def preprocess_raw_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Basic preprocessing: rename columns, handle missing values, remove duplicates.
    """
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")
    df = df.dropna(how="all")  # Drop empty rows
    df = df.drop_duplicates()
    
    if 'order_date' in df.columns:
        df['order_date'] = pd.to_datetime(df['order_date'], errors='coerce')
    
    return df

def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add basic time-based and derived features.
    """
    if 'order_date' in df.columns:
        df['order_month'] = df['order_date'].dt.to_period('M').astype(str)
        df['day_of_week'] = df['order_date'].dt.dayofweek
    return df

def encode_categoricals(df: pd.DataFrame, categorical_cols: list) -> pd.DataFrame:
    """
    One-hot or label encode categorical columns as needed.
    """
    for col in categorical_cols:
        if col in df.columns:
            df[col + "_enc"] = df[col].astype('category').cat.codes
    return df