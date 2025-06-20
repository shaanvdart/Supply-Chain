#!/usr/bin/env python3
"""
CLI entrypoint for the unified supply chain forecasting pipeline.
Allows running the full pipeline from the command line with arguments, or from notebooks/scripts via import.
"""
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "src")))
from pipelines.full_pipeline import run_full_pipeline
from src.utils.constants import DATA_PATH, ENCODING, MODEL_PATH

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run the full supply chain demand forecasting pipeline.")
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

    # Gather CLI arguments for reproducibility
    cli_args = vars(args)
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
        summary_json=args.summary_json,
        cli_args=cli_args
    )
