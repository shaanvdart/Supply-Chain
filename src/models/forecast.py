import os
import sys
import pandas as pd
import joblib
import logging

# CRITICAL: Set matplotlib backend BEFORE importing matplotlib.pyplot
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt
import seaborn as sns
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


def generate_visualizations(forecast_df: pd.DataFrame):
    print("Starting visualization generation...")
    os.makedirs("logs", exist_ok=True)

    if forecast_df.empty:
        logging.error("forecast_df is empty. Skipping visualization.")
        return

    if forecast_df["Predicted Sales per customer"].isna().all():
        logging.warning("All predictions are NaN. Skipping visualization.")
        return

    try:
        print("Processing data for visualization...")
        forecast_df = forecast_df.copy()  
        forecast_df["order date (DateOrders)"] = pd.to_datetime(forecast_df["order date (DateOrders)"])
        forecast_df = forecast_df.sort_values("order date (DateOrders)")

        print("Creating line plot...")
        # Line plot
        plt.figure(figsize=(12, 6))
        plt.plot(forecast_df["order date (DateOrders)"], forecast_df["Predicted Sales per customer"])
        plt.title("Predicted Sales per Customer Over Time")
        plt.xlabel("Order Date")
        plt.ylabel("Predicted Sales per Customer")
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.savefig("logs/forecast_trend_over_time.png", dpi=300, bbox_inches='tight')
        plt.close()
        print("Saved: logs/forecast_trend_over_time.png")

        print("Creating bar plot...")
        # Bar plot (Top 10 cities)
        top_cities = forecast_df.groupby("Customer City")["Predicted Sales per customer"]\
                                .mean().nlargest(10).sort_values()
        
        plt.figure(figsize=(10, 6))
        plt.barh(range(len(top_cities)), top_cities.values, color='skyblue')
        plt.yticks(range(len(top_cities)), top_cities.index)
        plt.title("Top 10 Cities by Avg Predicted Sales per Customer")
        plt.xlabel("Avg Predicted Sales per Customer")
        plt.tight_layout()
        plt.savefig("logs/top_10_cities_forecast.png", dpi=300, bbox_inches='tight')
        plt.close()
        print("Saved: logs/top_10_cities_forecast.png")

        print("Creating histogram...")
        # Histogram
        plt.figure(figsize=(8, 5))
        plt.hist(forecast_df["Predicted Sales per customer"], bins=50, alpha=0.7, color='purple')
        plt.title("Distribution of Predicted Sales per Customer")
        plt.xlabel("Predicted Sales per Customer")
        plt.ylabel("Frequency")
        plt.tight_layout()
        plt.savefig("logs/forecast_distribution.png", dpi=300, bbox_inches='tight')
        plt.close()
        print("Saved: logs/forecast_distribution.png")

        print("All forecast visualizations saved successfully in logs/")
        
    except Exception as e:
        logging.error(f"Error generating visualizations: {str(e)}")
        print(f"Error generating visualizations: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    print("Starting forecast process...")
    forecast_path = "data/raw/DataCoSupplyChainDataset.csv"
    output_df = forecast(forecast_path)
    output_df.to_csv("logs/forecast_results.csv", index=False)
    print("Forecast saved to logs/forecast_results.csv")
    generate_visualizations(output_df)
