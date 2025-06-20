'''src/data/load_data.py'''
import pandas as pd
import logging

logger = logging.getLogger(__name__)

def load_raw_data(path: str, encoding: str = "ISO-8859-1") -> pd.DataFrame:
    """
    Loads a CSV file into a pandas DataFrame.
    """
    try:
        df = pd.read_csv(path, encoding=encoding)
        logger.info(f"Loaded dataset from {path} with shape {df.shape}")
        return df
    except Exception as e:
        logger.error(f"Failed to load CSV: {e}")
        raise

