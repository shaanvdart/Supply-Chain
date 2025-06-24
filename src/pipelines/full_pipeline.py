'''src/pipelines/full_pipeline.py'''

import os
import logging
import pandas as pd
import sys
from pathlib import Path

current_dir = Path(__file__).parent
project_root = current_dir.parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "src"))

# Import pipeline components
try:
    from src.data.load_data import load_raw_data
    from src.data.preprocess import preprocess_raw_data, add_features, encode_categoricals
    from src.utils.constants import DATA_PATH, ENCODING, MODEL_PATH, get_run_timestamp
    from src.models.train_model import train_model
    from src.models.forecast import forecast, generate_visualizations, generate_market_insights
except ImportError as e:
    print(f"Import error in full_pipeline.py: {e}")
    print(f"Current working directory: {os.getcwd()}")
    print(f"Python path: {sys.path}")
    raise

# Pipeline version for reproducibility
PIPELINE_VERSION = "1.0.0"

# === Logging Setup ===
def setup_pipeline_logging(log_dir="logs"):
    """Setup logging for the pipeline"""
    os.makedirs(log_dir, exist_ok=True)
    
    # Create logger
    logger = logging.getLogger('pipeline')
    logger.setLevel(logging.INFO)
    
    # Avoid duplicate handlers
    if not logger.handlers:
        # File handler
        file_handler = logging.FileHandler(os.path.join(log_dir, "full_pipeline.log"))
        file_handler.setLevel(logging.INFO)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # Formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        # Add handlers
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
    
    return logger

def validate_inputs(data_path, model_path, output_dir):
    """Validate input parameters"""
    issues = []
    
    # Check data file
    if not os.path.exists(data_path):
        issues.append(f"Data file not found: {data_path}")
    
    # Create necessary directories
    try:
        os.makedirs(os.path.dirname(model_path), exist_ok=True)
        os.makedirs(output_dir, exist_ok=True)
    except Exception as e:
        issues.append(f"Cannot create directories: {e}")
    
    return issues

def run_full_pipeline(
    data_path=None,
    encoding=None,
    model_path=None,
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
    """
    Run the complete supply chain forecasting pipeline
    
    Args:
        data_path: Path to input CSV data file
        encoding: File encoding for CSV
        model_path: Directory to save trained model
        model_name: Filename for trained model
        forecast_output: CSV to save forecast results
        insights_output: PNG to save insights visualization
        output_dir: Directory to save all outputs
        **kwargs: Additional output paths for specific visualizations
        cli_args: CLI arguments for reproducibility
    """
    
    # Use defaults if not provided
    if data_path is None:
        data_path = DATA_PATH
    if encoding is None:
        encoding = ENCODING
    if model_path is None:
        model_path = MODEL_PATH
    
    # Setup logging
    logger = setup_pipeline_logging(output_dir)
    
    try:
        # --- Pipeline Initialization ---
        logger.info("=" * 60)
        logger.info("SUPPLY CHAIN FORECASTING PIPELINE STARTED")
        logger.info("=" * 60)
        
        # Validate inputs
        validation_issues = validate_inputs(data_path, model_path, output_dir)
        if validation_issues:
            for issue in validation_issues:
                logger.error(issue)
            raise ValueError(f"Input validation failed: {validation_issues}")
        
        # --- Reproducibility Metadata ---
        run_metadata = {
            "pipeline_version": PIPELINE_VERSION,
            "run_timestamp": get_run_timestamp(),
            "data_path": data_path,
            "model_path": model_path,
            "model_name": model_name,
            "output_dir": output_dir,
            "cli_args": cli_args
        }
        logger.info(f"Run metadata: {run_metadata}")
        
        # --- Step 1: Data Ingestion ---
        logger.info("Step 1: Loading raw data...")
        try:
            df = load_raw_data(data_path, encoding)
            logger.info(f"✅ Data loaded successfully. Shape: {df.shape}")
            logger.info(f"Columns: {list(df.columns)}")
        except Exception as e:
            logger.error(f"❌ Data loading failed: {e}")
            raise
        
        # --- Step 2: Data Cleaning & Preprocessing ---
        logger.info("Step 2: Preprocessing and cleaning data...")
        try:
            df_clean = preprocess_raw_data(df)
            logger.info(f"✅ Data preprocessing completed. Shape: {df_clean.shape}")
            
            # Log data quality metrics
            null_counts = df_clean.isnull().sum().sum()
            duplicate_counts = df_clean.duplicated().sum()
            logger.info(f"Data quality - Nulls: {null_counts}, Duplicates: {duplicate_counts}")
            
        except Exception as e:
            logger.error(f"❌ Data preprocessing failed: {e}")
            raise
        
        # --- Step 3: Feature Engineering ---
        logger.info("Step 3: Engineering features...")
        try:
            df_features = add_features(df_clean)
            logger.info(f"✅ Features added. Shape: {df_features.shape}")
            
            # Encode categorical variables
            categorical_columns = ["Type", "Delivery Status", "Category Name", "Customer City"]
            # Only encode columns that exist in the dataframe
            existing_categorical = [col for col in categorical_columns if col in df_features.columns]
            
            if existing_categorical:
                df_features = encode_categoricals(df_features, existing_categorical)
                logger.info(f"✅ Categorical encoding completed for: {existing_categorical}")
            else:
                logger.warning("⚠️ No categorical columns found for encoding")
            
            logger.info(f"Final feature engineering shape: {df_features.shape}")
            
        except Exception as e:
            logger.error(f"❌ Feature engineering failed: {e}")
            raise
        
        # --- Step 4: Model Training ---
        logger.info("Step 4: Training model...")
        try:
            full_model_path = os.path.join(model_path, model_name)
            trained_model = train_model(df_features, save_path=full_model_path)
            logger.info(f"✅ Model trained and saved to: {full_model_path}")
            
        except Exception as e:
            logger.error(f"❌ Model training failed: {e}")
            raise
        
        # --- Step 5: Forecasting ---
        logger.info("Step 5: Generating forecasts...")
        try:
            forecast_df = forecast(df_features, model_path=full_model_path)
            
            # Save forecast results
            os.makedirs(os.path.dirname(forecast_output), exist_ok=True)
            forecast_df.to_csv(forecast_output, index=False)
            logger.info(f"✅ Forecast results saved to: {forecast_output}")
            logger.info(f"Forecast shape: {forecast_df.shape}")
            
        except Exception as e:
            logger.error(f"❌ Forecasting failed: {e}")
            raise
        
        # --- Step 6a: Generate Visualizations ---
        logger.info("Step 6a: Generating visualizations...")
        try:
            generate_visualizations(
                forecast_df,
                output_dir=output_dir,
                trend_plot=trend_plot,
                city_plot=city_plot,
                dist_plot=dist_plot
            )
            logger.info("✅ Visualizations generated successfully")
            
        except Exception as e:
            logger.error(f"❌ Visualization generation failed: {e}")
            # Don't raise - visualizations are non-critical
            logger.warning("Continuing pipeline without visualizations")
        
        # --- Step 6b: Generate Market Insights ---
        logger.info("Step 6b: Generating market insights...")
        try:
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
            logger.info("✅ Market insights generated successfully")
            
            if insights_output:
                logger.info(f"Main insights visualization: {insights_output}")
            
        except Exception as e:
            logger.error(f"❌ Market insights generation failed: {e}")
            # Don't raise - insights are non-critical
            logger.warning("Continuing pipeline without market insights")
        
        # --- Pipeline Completion ---
        logger.info("=" * 60)
        logger.info("PIPELINE COMPLETED SUCCESSFULLY")
        logger.info("=" * 60)
        logger.info("Generated outputs:")
        logger.info(f"  • Trained model: {full_model_path}")
        logger.info(f"  • Forecasts: {forecast_output}")
        logger.info(f"  • Output directory: {output_dir}")
        logger.info("=" * 60)
        
        return {
            "status": "success",
            "model_path": full_model_path,
            "forecast_output": forecast_output,
            "output_dir": output_dir,
            "run_metadata": run_metadata
        }
        
    except Exception as e:
        logger.error("=" * 60)
        logger.error("PIPELINE FAILED")
        logger.error("=" * 60)
        logger.error(f"Error: {str(e)}", exc_info=True)
        raise

def main():
    """Main function for direct script execution"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run the full supply chain forecasting pipeline.")
    
    # Core arguments
    parser.add_argument('--data_path', type=str, default=DATA_PATH, 
                       help='Path to input CSV data file')
    parser.add_argument('--encoding', type=str, default=ENCODING, 
                       help='File encoding for CSV')
    parser.add_argument('--model_path', type=str, default=MODEL_PATH, 
                       help='Directory to save trained model')
    parser.add_argument('--model_name', type=str, default="lgbm_model.pkl", 
                       help='Filename for trained model')
    parser.add_argument('--forecast_output', type=str, default="logs/forecast_results.csv", 
                       help='CSV to save forecast results')
    parser.add_argument('--insights_output', type=str, default="logs/market_insights.png", 
                       help='PNG to save insights visualization')
    parser.add_argument('--output_dir', type=str, default="logs", 
                       help='Directory to save all outputs')
    
    # Optional output paths
    parser.add_argument('--trend_plot', type=str, help='Path for trend plot PNG')
    parser.add_argument('--city_plot', type=str, help='Path for city bar plot PNG')
    parser.add_argument('--dist_plot', type=str, help='Path for prediction distribution plot PNG')
    parser.add_argument('--top10_csv', type=str, help='Path for top 10 categories CSV')
    parser.add_argument('--bottom10_csv', type=str, help='Path for bottom 10 categories CSV')
    parser.add_argument('--top10_plot', type=str, help='Path for top 10 categories plot PNG')
    parser.add_argument('--rolling_plot', type=str, help='Path for rolling mean plot PNG')
    parser.add_argument('--city_vol_csv', type=str, help='Path for city volatility CSV')
    parser.add_argument('--city_vol_plot', type=str, help='Path for city volatility plot PNG')
    parser.add_argument('--outliers_csv', type=str, help='Path for outliers CSV')
    parser.add_argument('--summary_json', type=str, help='Path for market insights summary JSON')
    
    args = parser.parse_args()
    
    # Convert to dict for CLI args tracking
    cli_args = vars(args)
    
    # Run pipeline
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

if __name__ == "__main__":
    main()