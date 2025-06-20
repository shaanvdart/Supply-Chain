'''src/models/train_model.py'''
import sys
import os
import pandas as pd
import lightgbm as lgb
import joblib
import logging
import json
import matplotlib.pyplot as plt

from math import sqrt
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import LabelEncoder

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
from src.utils.constants import DATA_PATH, MODEL_PATH

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
'''src/data/preprocess_data.py'''
import pandas as pd
import logging

logger = logging.getLogger(__name__)

def drop_missing_and_duplicates(df: pd.DataFrame, required_cols: list) -> pd.DataFrame:
    """
    Drops rows with nulls in required columns and removes duplicates.
    """
    row_before = len(df)
    df_clean = df.dropna(subset=required_cols).drop_duplicates()
    row_after = len(df_clean)
    logger.info(f"Cleaned data: {row_before - row_after} rows removed")
    return df_clean

def parse_dates(df: pd.DataFrame, date_column: str, new_col: str = "Parsed Date") -> pd.DataFrame:
    """
    Parses date strings into datetime objects.
    """
    try:
        df[new_col] = pd.to_datetime(df[date_column], errors="raise")
        logger.info(f"Successfully parsed {date_column} to {new_col}")
        return df
    except Exception as e:
        logger.error(f"Date parsing failed for {date_column}: {e}")
        raise

def enforce_column_types(df: pd.DataFrame, schema: dict) -> pd.DataFrame:
    """
    Casts columns to types defined in a schema dict.
    """
    for col, dtype in schema.items():
        try:
            if dtype == "datetime":
                df[col] = pd.to_datetime(df[col], errors="coerce")
            elif dtype == "category":
                df[col] = df[col].astype("category")
            elif dtype == "float":
                df[col] = pd.to_numeric(df[col], errors="coerce")
            elif dtype == "int":
                df[col] = pd.to_numeric(df[col], errors="coerce", downcast="integer")
            logger.info(f"Cast column '{col}' to type '{dtype}'")
        except Exception as e:
            logger.warning(f"Failed to cast column '{col}': {e}")
    return df


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df["Parsed Date"] = pd.to_datetime(df["order date (DateOrders)"])
    df["Month"] = df["Parsed Date"].dt.month
    df["DayOfWeek"] = df["Parsed Date"].dt.dayofweek
    df["IsWeekend"] = df["DayOfWeek"] >= 5

    df = df.sort_values("Parsed Date")
    df["RollingMean7"] = df["Sales per customer"].rolling(window=7, min_periods=1).mean()
    df["Lag1"] = df["Sales per customer"].shift(1)

    return df.dropna(subset=["RollingMean7", "Lag1"])


def encode_categoricals(df: pd.DataFrame, cat_cols: list) -> pd.DataFrame:
    for col in cat_cols:
        le = LabelEncoder()
        df[col] = le.fit_transform(df[col].astype(str))
    return df


def train_model(df: pd.DataFrame):
    logging.info(f"Training model on data with shape: {df.shape}")

    features = [
        "Days for shipping (real)",
        "Days for shipment (scheduled)",
        "Benefit per order",
        "Month", "DayOfWeek", "IsWeekend",
        "Category Name", "Customer City", "Type",
        "RollingMean7", "Lag1"
    ]
    target = "Sales per customer"

    X = df[features]
    y = df[target]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    model = lgb.LGBMRegressor(objective="regression", n_estimators=100, learning_rate=0.1, random_state=42)
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)

    mae = mean_absolute_error(y_test, y_pred)
    rmse = sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)

    logging.info(f"MAE: {mae:.2f}")
    logging.info(f"RMSE: {rmse:.2f}")
    logging.info(f"R^2: {r2:.2f}")

    os.makedirs(MODEL_PATH, exist_ok=True)
    joblib.dump(model, os.path.join(MODEL_PATH, "lgbm_model.pkl"))
    logging.info("Model saved successfully.")

    importance_df = pd.DataFrame({
        'Feature': model.feature_name_,
        'Importance': model.feature_importances_
    }).sort_values(by='Importance', ascending=False)
    logging.info("Feature importances:\n" + str(importance_df))

    # Plot: Actual vs Predicted
    plt.figure(figsize=(8, 5))
    plt.scatter(y_test, y_pred, alpha=0.3)
    plt.xlabel("Actual Sales per Customer")
    plt.ylabel("Predicted Sales")
    plt.title("Actual vs Predicted Sales")
    plt.grid(True)
    plt.plot([y_test.min(), y_test.max()], [y_test.min(), y_test.max()], 'r--')
    plt.tight_layout()
    plt.savefig("logs/actual_vs_predicted.png")
    plt.close()

    # Plot: Residuals
    residuals = y_test - y_pred
    plt.figure(figsize=(8, 5))
    plt.hist(residuals, bins=50, color='skyblue', edgecolor='black')
    plt.title("Residual Distribution")
    plt.xlabel("Error")
    plt.ylabel("Frequency")
    plt.grid(True)
    plt.tight_layout()
    plt.savefig("logs/residuals_histogram.png")
    plt.close()

    # Save metrics to JSON
    metrics = {
        "MAE": round(mae, 2),
        "RMSE": round(rmse, 2),
        "R2": round(r2, 2)
    }

    with open("logs/metrics.json", "w") as f:
        json.dump(metrics, f, indent=4)

    return model

    logging.info("Evaluation metrics and plots saved.")


if __name__ == "__main__":
    # For standalone runs, load and preprocess data here
    df = pd.read_csv(DATA_PATH, encoding='ISO-8859-1')
    df = add_features(df)
    df = encode_categoricals(df, ["Type", "Delivery Status", "Category Name", "Customer City"])
    train_model(df)
