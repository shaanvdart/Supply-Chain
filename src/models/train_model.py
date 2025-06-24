'''src/models/train_model.py'''
import os
import sys
import logging
import joblib
import json
import pandas as pd
import lightgbm as lgb
import matplotlib.pyplot as plt

from math import sqrt
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import LabelEncoder

# Add root to sys path for imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
from src.utils.constants import DATA_PATH, ENCODING, MODEL_PATH

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df["Month"] = df["order_date"].dt.month
    df["DayOfWeek"] = df["order_date"].dt.dayofweek
    df["IsWeekend"] = df["DayOfWeek"] >= 5

    df = df.sort_values("order_date")
    df["RollingMean7"] = df["revenue"].rolling(window=7, min_periods=1).mean()
    df["Lag1"] = df["revenue"].shift(1)

    return df.dropna(subset=["RollingMean7", "Lag1"])

def encode_categoricals(df: pd.DataFrame, cat_cols: list) -> pd.DataFrame:
    for col in cat_cols:
        le = LabelEncoder()
        df[col] = le.fit_transform(df[col].astype(str))
    return df

def train_model(df: pd.DataFrame):
    logging.info(f"Training model on dataset with shape: {df.shape}")

    features = [
        "order_qty", "Month", "DayOfWeek", "IsWeekend",
        "RollingMean7", "Lag1",
        "city", "category", "channel", "delivery_status", "customer_type", "country"
    ]
    target = "revenue"

    # Ensure categorical columns are encoded
    df = encode_categoricals(df, ["city", "category", "channel", "delivery_status", "customer_type", "country"])

    X = df[features]
    y = df[target]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    model = lgb.LGBMRegressor(objective="regression", n_estimators=100, learning_rate=0.1, random_state=42)
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)

    # Evaluation
    mae = mean_absolute_error(y_test, y_pred)
    rmse = sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)

    logging.info(f"MAE: {mae:.2f}")
    logging.info(f"RMSE: {rmse:.2f}")
    logging.info(f"R²: {r2:.2f}")

    os.makedirs(MODEL_PATH, exist_ok=True)
    model_path = os.path.join(MODEL_PATH, "lgbm_model.pkl")
    joblib.dump(model, model_path)
    logging.info(f"Model saved at {model_path}")

    # Feature importance
    importance_df = pd.DataFrame({
        "Feature": model.feature_name_,
        "Importance": model.feature_importances_
    }).sort_values(by="Importance", ascending=False)
    logging.info("\n" + str(importance_df))

    # Metrics to JSON
    metrics = {
        "MAE": round(mae, 2),
        "RMSE": round(rmse, 2),
        "R2": round(r2, 2)
    }
    with open("logs/metrics.json", "w") as f:
        json.dump(metrics, f, indent=4)

    return model

if __name__ == "__main__":
    if not os.path.exists(DATA_PATH):
        logging.error(f"❌ Dataset not found at {DATA_PATH}")
        sys.exit(1)

    df = pd.read_csv(DATA_PATH, encoding=ENCODING)
    df = add_features(df)
    trained_model = train_model(df)
