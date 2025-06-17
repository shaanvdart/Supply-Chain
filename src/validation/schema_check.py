'''src/validation/schema_check.py'''
import logging
from typing import List, Dict, Any
import pandas as pd

logger = logging.getLogger(__name__)

def check_missing_columns(df: pd.DataFrame, required_cols: List[str]) -> List[str]:
    """
    Returns a list of missing columns from the DataFrame.
    """
    missing = [col for col in required_cols if col not in df.columns]
    if missing:
        logger.error(f"Missing columns: {missing}")
    else:
        logger.info("All required columns are present.")
    return missing

def summarize_nulls(df: pd.DataFrame, cols: List[str]) -> Dict[str, int]:
    """
    Returns a dictionary of null value counts for each column.
    """
    nulls = df[cols].isnull().sum().to_dict()
    logger.info(f"Null value summary: {nulls}")
    return nulls
