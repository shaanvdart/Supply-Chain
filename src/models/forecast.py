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


# Utility: ensure all parent directories exist for any output file
def ensure_dir_for_file(filepath):
    dirpath = os.path.dirname(filepath)
    if dirpath:
        os.makedirs(dirpath, exist_ok=True)

def load_model(model_name: str = "lgbm_model.pkl"):
    model_path = os.path.join(MODEL_PATH, model_name)
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model file not found: {model_path}")
    logging.info(f"Loading model from {model_path}")
    return joblib.load(model_path)

def classify_customer_type(row):
    consumer_keywords = ["Clothes", "Shoes", "Cosmetics", "Toys", "Household", "Sporting", "Personal"]
    category = str(row.get("Category Name", "")).lower()
    if any(keyword.lower() in category for keyword in consumer_keywords):
        return "Consumer"
    return "Enterprise"


def preprocess_input(df: pd.DataFrame) -> pd.DataFrame:
    df = add_features(df)
    df = encode_categoricals(df, ["Type", "Delivery Status", "Category Name", "Customer City"])
    features = [
        "Days for shipping (real)", "Days for shipment (scheduled)", "Benefit per order",
        "Month", "DayOfWeek", "IsWeekend", "Category Name", "Customer City", "Type",
        "RollingMean7", "Lag1"
    ]
    return df[features]


def forecast(input_data: Union[pd.DataFrame, str]) -> pd.DataFrame:
    if isinstance(input_data, str):
        df = pd.read_csv(input_data, encoding="ISO-8859-1")
    else:
        df = input_data.copy()

    model = load_model()
    df["Customer Type"] = df.apply(classify_customer_type, axis=1)

    df_prepared = preprocess_input(df)
    predictions = model.predict(df_prepared)

    # Align input and predictions
    df = df.iloc[-len(predictions):].copy()
    df["Predicted Sales per customer"] = predictions

    logging.info(f"Forecast completed for {len(df)} rows")
    return df


def correlation_analysis(df: pd.DataFrame, output_dir="logs"):
    os.makedirs(output_dir, exist_ok=True)
    subset = df[["Late_delivery_risk", "Benefit per order", "Predicted Sales per customer"]].dropna()
    corr_matrix = subset.corr()

    plt.figure(figsize=(6, 5))
    sns.heatmap(corr_matrix, annot=True, cmap="coolwarm", fmt=".2f")
    plt.title("Correlation Between Late Delivery, Profit, and Sales")
    plt.tight_layout()
    path = os.path.join(output_dir, "correlation_heatmap.png")
    plt.savefig(path, dpi=300)
    plt.close()
    print(f"Saved: {path}")


def generate_visualizations(forecast_df: pd.DataFrame, output_dir: str = "logs", trend_plot: str = None, city_plot: str = None, dist_plot: str = None):
    print("Starting visualization generation...")
    os.makedirs(output_dir, exist_ok=True)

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

        # --- Forecast Trend Over Time ---
        plt.figure(figsize=(12, 5))
        trend = forecast_df.groupby("order date (DateOrders)")["Predicted Sales per customer"].sum()
        plt.plot(trend.index, trend.values)
        plt.title("Forecasted Sales Trend Over Time")
        plt.xlabel("Date")
        plt.ylabel("Predicted Sales per Customer")
        plt.tight_layout()
        trend_plot = trend_plot or os.path.join(output_dir, "forecast_trend_over_time.png")
        ensure_dir_for_file(trend_plot)
        plt.savefig(trend_plot, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"Saved: {trend_plot}")

        # --- Top 10 Cities by Forecast ---
        plt.figure(figsize=(10, 6))
        city_forecast = forecast_df.groupby("Customer City")["Predicted Sales per customer"].mean().sort_values(ascending=False).head(10)
        sns.barplot(x=city_forecast.values, y=city_forecast.index, color=sns.color_palette("viridis", 1)[0])
        plt.title("Top 10 Cities by Forecasted Sales")
        plt.xlabel("Predicted Sales per Customer")
        plt.ylabel("Customer City")
        plt.tight_layout()
        city_plot = city_plot or os.path.join(output_dir, "top_10_cities_forecast.png")
        ensure_dir_for_file(city_plot)
        plt.savefig(city_plot, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"Saved: {city_plot}")

        # --- Distribution of Predictions ---
        plt.figure(figsize=(8, 5))
        plt.hist(forecast_df["Predicted Sales per customer"], bins=50, color='skyblue', edgecolor='black')
        plt.title("Distribution of Predicted Sales per Customer")
        plt.xlabel("Predicted Sales per Customer")
        plt.ylabel("Frequency")
        plt.tight_layout()
        dist_plot = dist_plot or os.path.join(output_dir, "forecast_distribution.png")
        ensure_dir_for_file(dist_plot)
        plt.savefig(dist_plot, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"Saved: {dist_plot}")

        print(f"All forecast visualizations saved successfully in {output_dir}/")
        
    except Exception as e:
        logging.error(f"Error generating visualizations: {str(e)}")
        print(f"Error generating visualizations: {str(e)}")
        import traceback

def visualize_customer_type_distribution(df: pd.DataFrame, output_dir="logs"):
    os.makedirs(output_dir, exist_ok=True)
    summary = df.groupby("Customer Type")["Predicted Sales per customer"].sum()
    total = summary.sum()
    share = (summary / total * 100).round(2)

    plt.figure(figsize=(6, 6))
    plt.pie(share, labels=share.index, autopct='%1.1f%%', startangle=140, colors=sns.color_palette("Set2"))
    plt.title("Revenue Distribution by Customer Type")
    plt.tight_layout()
    path = os.path.join(output_dir, "revenue_share_by_customer_type.png")
    plt.savefig(path, dpi=300)
    plt.close()
    print(f"Saved: {path}")

def generate_market_insights(
    forecast_df: pd.DataFrame,
    output_dir: str = "logs",
    top10_csv: str = None,
    bottom10_csv: str = None,
    top10_plot: str = None,
    rolling_plot: str = None,
    city_vol_csv: str = None,
    city_vol_plot: str = None,
    outliers_csv: str = None,
    summary_json: str = None,
    run_metadata: dict = None
):
    """
    Generate enhanced market insights and save plots/tables to output_dir or custom paths.
    """
    os.makedirs(output_dir, exist_ok=True)
    df = forecast_df.copy()
    df["order date (DateOrders)"] = pd.to_datetime(df["order date (DateOrders)"])
    
    # --- Top 10 and Bottom 10 Product Categories by Predicted Sales ---
    top10 = bottom10 = city_vol = None
    if "Category Name" in df.columns:
        cat_sales = df.groupby("Category Name")["Predicted Sales per customer"].mean().sort_values(ascending=False)
        top10 = cat_sales.head(10)
        bottom10 = cat_sales.tail(10)

        top10_csv = top10_csv or os.path.join(output_dir, "top10_categories.csv")
        bottom10_csv = bottom10_csv or os.path.join(output_dir, "bottom10_categories.csv")
        top10.to_csv(top10_csv, header=True)
        bottom10.to_csv(bottom10_csv, header=True)
        plt.figure(figsize=(10, 5))
        sns.barplot(x=top10.values, y=top10.index, color=sns.color_palette("crest", 1)[0])
        plt.title("Top 10 Product Categories by Predicted Sales")
        plt.xlabel("Avg Predicted Sales per Customer")
        plt.ylabel("Category Name")
        plt.tight_layout()
        top10_plot = top10_plot or os.path.join(output_dir, "top10_categories.png")
        plt.savefig(top10_plot)
        plt.close()

    # --- 30-day Rolling Mean Trend ---
    if "order date (DateOrders)" in df.columns:
        df = df.sort_values("order date (DateOrders)")
        df["rolling_mean_30d"] = df["Predicted Sales per customer"].rolling(window=30, min_periods=1).mean()
        plt.figure(figsize=(12, 5))
        plt.plot(df["order date (DateOrders)"], df["rolling_mean_30d"])
        plt.title("30-Day Rolling Mean of Predicted Sales")
        plt.xlabel("Date")
        plt.ylabel("Rolling Mean (30d)")
        plt.tight_layout()
        rolling_plot = rolling_plot or os.path.join(output_dir, "rolling_mean_30d.png")
        plt.savefig(rolling_plot)
        plt.close()

    # --- Demand Volatility by City ---
    if "Customer City" in df.columns:
        city_vol = df.groupby("Customer City")["Predicted Sales per customer"].std().sort_values(ascending=False)
        city_vol_csv = city_vol_csv or os.path.join(output_dir, "city_demand_volatility.csv")
        city_vol.to_csv(city_vol_csv, header=True)
        plt.figure(figsize=(10, 5))
        sns.barplot(x=city_vol.head(10).values, y=city_vol.head(10).index, color=sns.color_palette("flare", 1)[0])
        plt.title("Top 10 Cities by Demand Volatility")
        plt.xlabel("Std Dev of Predicted Sales")
        plt.ylabel("Customer City")
        plt.tight_layout()
        city_vol_plot = city_vol_plot or os.path.join(output_dir, "top10_cities_volatility.png")
        plt.savefig(city_vol_plot)
        plt.close()

    # --- Outlier Detection ---
    outliers = df[(df["Predicted Sales per customer"] > df["Predicted Sales per customer"].mean() + 3*df["Predicted Sales per customer"].std()) |
                  (df["Predicted Sales per customer"] < df["Predicted Sales per customer"].mean() - 3*df["Predicted Sales per customer"].std())]
    if not outliers.empty:
        outliers_csv = outliers_csv or os.path.join(output_dir, "forecast_outliers.csv")
        outliers.to_csv(outliers_csv, index=False)

    # --- Narrative Summary ---
    narrative_lines = []
    # Add reproducibility metadata to narrative
    if run_metadata:
        narrative_lines.append(f"Pipeline version: {run_metadata.get('pipeline_version')}")
        ts = run_metadata.get('run_timestamp', {})
        if ts:
            narrative_lines.append(f"Run timestamp (local): {ts.get('local')}")
            narrative_lines.append(f"Run timestamp (UTC): {ts.get('utc')}")
        if run_metadata.get('data_path'):
            narrative_lines.append(f"Input data: {run_metadata['data_path']}")
        if run_metadata.get('model_name'):
            narrative_lines.append(f"Model: {run_metadata['model_name']}")
        if run_metadata.get('cli_args'):
            narrative_lines.append(f"CLI args: {run_metadata['cli_args']}")
        narrative_lines.append("")
    # Top category/city
    if top10 is not None and not top10.empty:
        top_cat = top10.index[0]
        top_cat_val = top10.iloc[0]
        narrative_lines.append(f"Top product category: '{top_cat}' with predicted sales per customer of {top_cat_val:.2f}.")
    if city_vol is not None and not city_vol.empty:
        most_volatile_city = city_vol.index[0]
        most_volatile_val = city_vol.iloc[0]
        narrative_lines.append(f"Most volatile city: '{most_volatile_city}' (std dev: {most_volatile_val:.2f}).")
    # Trend detection
    trend_msg = ""
    if "rolling_mean_30d" in df.columns:
        last30 = df["rolling_mean_30d"].tail(30)
        if len(last30) > 1:
            delta = last30.iloc[-1] - last30.iloc[0]
            if abs(delta) < 1e-6:
                trend_msg = "Market trend is stable over the last 30 days."
            elif delta > 0:
                trend_msg = f"Market trend is UP (+{delta:.2f}) over the last 30 days."
            else:
                trend_msg = f"Market trend is DOWN ({delta:.2f}) over the last 30 days."
            narrative_lines.append(trend_msg)
    # Recommendations
    recommendations = []
    if top10 is not None and not top10.empty:
        recommendations.append(f"Consider increasing stock or marketing for '{top10.index[0]}' and other top categories.")
    if bottom10 is not None and not bottom10.empty:
        recommendations.append(f"Review pricing or promotion strategies for bottom categories like '{bottom10.index[0]}'.")
    if city_vol is not None and city_vol.iloc[0] > 2 * city_vol.mean():
        recommendations.append(f"Monitor demand volatility in '{city_vol.index[0]}'—large fluctuations detected.")
    if int(outliers.shape[0]) > 0:
        recommendations.append(f"Investigate {int(outliers.shape[0])} outlier(s) detected in predicted sales.")
    if recommendations:
        narrative_lines.append("Recommendations:")
        for rec in recommendations:
            narrative_lines.append(f"  - {rec}")
    # Combine narrative
    narrative = "\n".join(narrative_lines)
    print("\nMARKET INSIGHTS SUMMARY:\n" + narrative + "\n")
    # Write narrative to .txt file
    narrative_txt = os.path.join(output_dir, "market_insights_narrative.txt")
    ensure_dir_for_file(narrative_txt)
    with open(narrative_txt, "w") as f:
        f.write(narrative)
    # --- Summary Statistics ---
    summary = {
        "Predicted Sales per customer": df["Predicted Sales per customer"].describe().to_dict(),
        "Top 10 Categories": top10.to_dict() if top10 is not None else {},
        "Bottom 10 Categories": bottom10.to_dict() if bottom10 is not None else {},
        "Top 5 Volatile Cities": city_vol.head(5).to_dict() if city_vol is not None else {},
        "Outlier Count": int(outliers.shape[0]),
        "narrative": narrative,
        "run_metadata": run_metadata if run_metadata else {}
    }
    import json
    summary_json = summary_json or os.path.join(output_dir, "market_insights_summary.json")
    ensure_dir_for_file(summary_json)
    with open(summary_json, "w") as f:
        json.dump(summary, f, indent=4)
    print(f"Enhanced market insights generated and saved in {os.path.dirname(summary_json)}/.")


if __name__ == "__main__":
    print("Starting forecast process...")
    forecast_path = "data/raw/DataCoSupplyChainDataset.csv"
    output_df = forecast(forecast_path)
    output_df.to_csv("logs/forecast_results.csv", index=False)
    print("Forecast saved to logs/forecast_results.csv")
    generate_visualizations(output_df)
    correlation_analysis(output_df)
    visualize_customer_type_distribution(output_df)
