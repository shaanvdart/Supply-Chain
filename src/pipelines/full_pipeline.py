'''src/pipelines/full_pipeline.py'''

import os
import logging
import pandas as pd
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from src.data.load_data import load_raw_data
from src.data.preprocess import preprocess_raw_data, add_features, encode_categoricals
from src.utils.constants import DATA_PATH, ENCODING, MODEL_PATH, PIPELINE_VERSION, get_run_timestamp
from src.models.train_model import train_model
from src.models.forecast import forecast, generate_visualizations

# === Logging Setup ===
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    filename="logs/full_pipeline.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)

def run_full_pipeline(
    data_path=DATA_PATH,
    encoding=ENCODING,
    model_path=MODEL_PATH,
    model_name="lgbm_model.pkl",
    forecast_output="logs/forecast_results.csv",
    insights_output="logs/market_insights.png",
    output_dir="logs",
    trend_plot=None,
    city_plot=None,
    dist_plot=None,
    top10_csv=None,
    bottom10_csv=None,
    top10_plot=None,
    rolling_plot=None,
    city_vol_csv=None,
    city_vol_plot=None,
    outliers_csv=None,
    summary_json=None,
    cli_args=None
):
    # --- Reproducibility Metadata ---
    run_metadata = {
        "pipeline_version": PIPELINE_VERSION,
        "run_timestamp": get_run_timestamp(),
        "data_path": data_path,
        "model_path": model_path,
        "model_name": model_name,
        "cli_args": cli_args
    }
    logger.info(f"Starting full pipeline... Run metadata: {run_metadata}")
    # 1. Data Ingestion
    df = load_raw_data(data_path, encoding)
    logger.info(f"Loaded data shape: {df.shape}")

    # 2. Data Cleaning & Preprocessing
    df_clean = preprocess_raw_data(df)
    logger.info(f"Data shape after cleaning: {df_clean.shape}")

    # 3. Feature Engineering (add features, encode categoricals)
    df_features = add_features(df_clean)
    df_features = encode_categoricals(df_features, ["Type", "Delivery Status", "Category Name", "Customer City"])
    logger.info(f"Data shape after feature engineering: {df_features.shape}")

    # 4. Model Training
    logger.info("Training model...")
    trained_model = train_model(df_features)
    logger.info(f"Model trained and saved to {model_path}")

    # 5. Market Insight Generation (Forecast + Visualizations)
    logger.info("Generating forecasts and insights...")
    forecast_df = forecast(df_features)
    forecast_df.to_csv(forecast_output, index=False)
    logger.info(f"Forecast results saved to {forecast_output}")
    from src.models.forecast import generate_visualizations, generate_market_insights
    generate_visualizations(
        forecast_df,
        output_dir=output_dir,
        trend_plot=trend_plot,
        city_plot=city_plot,
        dist_plot=dist_plot
    )
    generate_market_insights(
        forecast_df,
        output_dir=output_dir,
        top10_csv=top10_csv,
        bottom10_csv=bottom10_csv,
        top10_plot=top10_plot,
        rolling_plot=rolling_plot,
        city_vol_csv=city_vol_csv,
        city_vol_plot=city_vol_plot,
        outliers_csv=outliers_csv,
        summary_json=summary_json,
        run_metadata=run_metadata
    )
    logger.info("Enhanced market insights generated and saved.")
    logger.info(f"Insights visualization saved to {insights_output}")
    logger.info("Full pipeline completed successfully.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Run the full supply chain forecasting pipeline.")
    parser.add_argument('--data_path', type=str, default=DATA_PATH, help='Path to input CSV data file')
    parser.add_argument('--encoding', type=str, default=ENCODING, help='File encoding for CSV')
    parser.add_argument('--model_path', type=str, default=MODEL_PATH, help='Directory to save trained model')
    parser.add_argument('--model_name', type=str, default="lgbm_model.pkl", help='Filename for trained model')
    parser.add_argument('--forecast_output', type=str, default="logs/forecast_results.csv", help='CSV to save forecast results')
    parser.add_argument('--insights_output', type=str, default="logs/market_insights.png", help='PNG to save insights visualization')
    parser.add_argument('--output_dir', type=str, default="logs", help='Directory to save all outputs (plots, CSVs, summaries)')
    parser.add_argument('--trend_plot', type=str, default=None, help='Path for trend plot PNG')
    parser.add_argument('--city_plot', type=str, default=None, help='Path for city bar plot PNG')
    parser.add_argument('--dist_plot', type=str, default=None, help='Path for prediction distribution plot PNG')
    parser.add_argument('--top10_csv', type=str, default=None, help='Path for top 10 categories CSV')
    parser.add_argument('--bottom10_csv', type=str, default=None, help='Path for bottom 10 categories CSV')
    parser.add_argument('--top10_plot', type=str, default=None, help='Path for top 10 categories plot PNG')
    parser.add_argument('--rolling_plot', type=str, default=None, help='Path for rolling mean plot PNG')
    parser.add_argument('--city_vol_csv', type=str, default=None, help='Path for city volatility CSV')
    parser.add_argument('--city_vol_plot', type=str, default=None, help='Path for city volatility plot PNG')
    parser.add_argument('--outliers_csv', type=str, default=None, help='Path for outliers CSV')
    parser.add_argument('--summary_json', type=str, default=None, help='Path for market insights summary JSON')
    args = parser.parse_args()

    run_full_pipeline(
        data_path=args.data_path,
        encoding=args.encoding,
        model_path=args.model_path,
        model_name=args.model_name,
        forecast_output=args.forecast_output,
        insights_output=args.insights_output,
        output_dir=args.output_dir,
        trend_plot=args.trend_plot,
        city_plot=args.city_plot,
        dist_plot=args.dist_plot,
        top10_csv=args.top10_csv,
        bottom10_csv=args.bottom10_csv,
        top10_plot=args.top10_plot,
        rolling_plot=args.rolling_plot,
        city_vol_csv=args.city_vol_csv,
        city_vol_plot=args.city_vol_plot,
        outliers_csv=args.outliers_csv,
        summary_json=args.summary_json
    )
