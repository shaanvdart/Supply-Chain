import os
import sys
import pandas as pd
import joblib
import logging
from typing import Union

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
from src.utils.constants import MODEL_PATH
from src.data.preprocess import add_features, encode_categoricals

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

def load_model(model_name: str = "lgbm_model.pkl"):
    model_path = os.path.join(MODEL_PATH, model_name)
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model file not found: {model_path}")
    logging.info(f"Loading model from {model_path}")
    return joblib.load(model_path)

def preprocess_input(df: pd.DataFrame) -> pd.DataFrame:
    df = add_features(df)
    df = encode_categoricals(df, ["Type", "Delivery Status", "Category Name", "Customer City"])

    features = [
        "Days for shipping (real)",
        "Days for shipment (scheduled)",
        "Benefit per order",
        "Month", "DayOfWeek", "IsWeekend",
        "Category Name", "Customer City", "Type",
        "RollingMean7", "Lag1"
    ]
    return df[features]

def forecast(input_data: Union[pd.DataFrame, str]) -> pd.DataFrame:
    if isinstance(input_data, str):
        df = pd.read_csv(input_data, encoding="ISO-8859-1")
    else:
        df = input_data.copy()

    model = load_model()

    original_df = df.copy()

    df_prepared = preprocess_input(df)

    predictions = model.predict(df_prepared)

    trimmed_df = original_df.iloc[-len(df_prepared):].copy()
    trimmed_df["Predicted Sales per customer"] = predictions

    logging.info(f"Forecast completed for {len(trimmed_df)} rows")
    return trimmed_df[["order date (DateOrders)", "Customer City", "Predicted Sales per customer"]]


if __name__ == "__main__":
    forecast_path = "data/raw/DataCoSupplyChainDataset.csv"
    output_df = forecast(forecast_path)
    output_df.to_csv("logs/forecast_results.csv", index=False)
    print("✅ Forecast saved to logs/forecast_results.csv")