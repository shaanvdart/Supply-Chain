from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import joblib
import numpy as np
from datetime import datetime, timedelta
import lightgbm as lgb
import sys
import os
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
from typing import Dict, Any, Optional

class ScenarioForecastRequest(BaseModel):
    scenario: Dict[str, Any]
    days: int = 30
    start_date: Optional[str] = None  # 'YYYY-MM-DD'
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import warnings
warnings.filterwarnings('ignore')

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from src.utils.constants import DATA_PATH, MODEL_PATH

app = FastAPI(title="ML Supply Chain Forecast API", version="1.0.0")

parsed_dataset_cache = None
last_dataset_hash = None

# Health check endpoint for frontend
@app.get("/api/health")
async def health_check():
    return {"status": "ok", "message": "Backend is healthy"}

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"], 
)

import pandas as pd

# Load dataset as CSV
loaded_dataset = pd.read_csv(DATA_PATH)

# Load model as pickle
import os
model_file = os.path.join(MODEL_PATH, "supply_chain_model.pkl")
loaded_model = joblib.load(model_file)


class LoadDatasetRequest(BaseModel):
    data_path: str = "DATA_PATH"
    format: str = "auto"

class LoadModelRequest(BaseModel):
    model_path: str
    model_type: str = "pickle"

class PredictRequest(BaseModel):
    forecast_days: int = 30
    start_date: str
    use_historical_data: bool = True
    model_params: Dict[str, Any] = {}

class RetrainRequest(BaseModel):
    retrain_params: Dict[str, Any] = {}
    use_latest_data: bool = True
    save_model: bool = True

class HighDemandRequest(BaseModel):
    top_n: int = 10
    period_days: int = 30
    metric: str = "revenue"  # revenue, quantity, or frequency

class MonthlyPeakRequest(BaseModel):
    months_back: int = 12
    aggregate_by: str = "revenue"


def parse_mixed_dates(date_series):
    """
    Parse mixed date formats in the dataset
    Handles both Indian (YYYY-MM-DD) and US (YYYY-MM-DD HH:MM:SS) formats
    """
    parsed_dates = []
    invalid_count = 0
    
    for date_val in date_series:
        if pd.isna(date_val):
            parsed_dates.append(pd.NaT)
            continue
            
        date_str = str(date_val).strip()
        parsed_date = None
        
        # Try different date formats
        date_formats = [
            '%Y-%m-%d %H:%M:%S',  # US format with time
            '%Y-%m-%d',           # Indian/ISO format
            '%d-%m-%Y',           # DD-MM-YYYY
            '%m/%d/%Y',           # MM/DD/YYYY
            '%d/%m/%Y',           # DD/MM/YYYY
            '%Y/%m/%d',           # YYYY/MM/DD
        ]
        
        for fmt in date_formats:
            try:
                parsed_date = pd.to_datetime(date_str, format=fmt)
                break
            except (ValueError, TypeError):
                continue
        
        # If no format worked, try pandas automatic parsing
        if parsed_date is None:
            try:
                parsed_date = pd.to_datetime(date_str, infer_datetime_format=True)
            except:
                parsed_date = pd.NaT
                invalid_count += 1
        
        parsed_dates.append(parsed_date)
    
    if invalid_count > 0:
        print(f"⚠️  Could not parse {invalid_count} dates out of {len(date_series)} total dates")
    else:
        print(f"✅ Successfully parsed all {len(date_series)} dates")
    
    return pd.Series(parsed_dates)

def get_quantity_column_name(df: pd.DataFrame) -> Optional[str]:
    """Find the quantity column in the dataset"""
    possible_quantity_cols = [
        'quantity', 'qty', 'units', 'amount', 'count', 
        'order_quantity', 'product_quantity', 'items'
    ]
    
    for col in possible_quantity_cols:
        if col in df.columns:
            return col
    
    # If no exact match, look for columns containing these keywords
    for col in df.columns:
        col_lower = col.lower()
        if any(keyword in col_lower for keyword in ['quantity', 'qty', 'units', 'amount']):
            return col
    
    return None

def preprocess_dataset_once(df: pd.DataFrame) -> pd.DataFrame:
    """Preprocess dataset once and cache the result"""
    df_processed = df.copy()
    
    # Parse dates once
    if 'order_date' in df_processed.columns:
        print("🔄 Parsing dates (one-time preprocessing)...")
        df_processed['order_date'] = parse_mixed_dates(df_processed['order_date'])
        
        # Drop invalid dates
        invalid_dates = df_processed[df_processed['order_date'].isnull()]
        if not invalid_dates.empty:
            print(f"❌ Invalid dates found: {len(invalid_dates)} rows")
            df_processed = df_processed.dropna(subset=['order_date'])
            print(f"✅ Cleaned data: {len(df_processed)} rows remaining")
        
        # Sort by order_date once
        df_processed = df_processed.sort_values('order_date').reset_index(drop=True)
        print("✅ Dates parsed and sorted")
    
    # Add feature engineering once
    df_processed = add_feature_engineering(df_processed)
    
    return df_processed

@app.on_event("startup")
async def startup_event():
    """Load model and dataset on startup with preprocessing"""
    global loaded_model, loaded_dataset, model_features, historical_data, parsed_dataset_cache, last_dataset_hash
    
    try:
        # Load the pre-trained model
        model_path = os.path.join(MODEL_PATH, "supply_chain_model.pkl")
        if os.path.exists(model_path):
            loaded_model = joblib.load(model_path)
            print(f"✅ Model loaded successfully from {model_path}")
            
            # Get model features if available
            if hasattr(loaded_model, 'feature_name_'):
                model_features = loaded_model.feature_name_
            elif hasattr(loaded_model, 'feature_names_in_'):
                model_features = loaded_model.feature_names_in_
            
        # Load and preprocess dataset once
        if os.path.exists(DATA_PATH):
            print("🔄 Loading and preprocessing dataset...")
            loaded_dataset = pd.read_csv(DATA_PATH)
            
            # Parse dates once and cache the result
            parsed_dataset_cache = preprocess_dataset_once(loaded_dataset)
            last_dataset_hash = hash(str(loaded_dataset.shape))
            
            historical_data = prepare_historical_data(parsed_dataset_cache)
            print(f"✅ Dataset loaded and preprocessed: {loaded_dataset.shape}")
        
    except Exception as e:
        print(f"❌ Error during startup: {e}")


# NEW ENDPOINT: High Demand Products
@app.get("/api/high-demand-products")
async def get_high_demand_products():
    """Get high demand products with default parameters"""
    try:
        if loaded_dataset is None:
            raise HTTPException(status_code=400, detail="No dataset loaded")
        
        # Use default parameters
        request = HighDemandRequest()
        return await analyze_high_demand_products(request)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing high demand products: {str(e)}")

@app.post("/api/high-demand-products")
async def analyze_high_demand_products(request: HighDemandRequest):
    """Analyze high demand products based on various metrics"""
    try:
        if loaded_dataset is None:
            raise HTTPException(status_code=400, detail="No dataset loaded")
        
        df = loaded_dataset.copy()
        
       
        
        # Filter by period if specified
        if request.period_days > 0 and 'order_date' in df.columns:
            cutoff_date = df['order_date'].max() - timedelta(days=request.period_days)
            df = df[df['order_date'] >= cutoff_date]
        
        # Identify product column
        product_col = None
        if 'product_name' in df.columns:
            product_col = 'product_name'
        elif 'product_id' in df.columns:
            product_col = 'product_id'
        elif 'product' in df.columns:
            product_col = 'product'
        
        if product_col is None:
            raise HTTPException(status_code=400, detail="No product column found in dataset")
        
        # Get quantity column name
        quantity_col = get_quantity_column_name(df)
        
        # Group by product and calculate metrics
        if request.metric == "revenue" and 'revenue' in df.columns:
            agg_dict = {
                'revenue': ['sum', 'mean', 'count']
            }
            if quantity_col:
                agg_dict[quantity_col] = 'sum'
            
            product_metrics = df.groupby(product_col).agg(agg_dict).reset_index()
            
            # Flatten column names
            columns = [product_col, 'total_revenue', 'avg_revenue', 'order_count']
            if quantity_col:
                columns.append('total_quantity')
            
            product_metrics.columns = columns
            
            # Sort by total revenue
            product_metrics = product_metrics.sort_values('total_revenue', ascending=False)
            sort_column = 'total_revenue'
            
        elif request.metric == "quantity" and quantity_col:
            agg_dict = {
                quantity_col: ['sum', 'mean', 'count']
            }
            if 'revenue' in df.columns:
                agg_dict['revenue'] = 'sum'
            
            product_metrics = df.groupby(product_col).agg(agg_dict).reset_index()
            
            columns = [product_col, 'total_quantity', 'avg_quantity', 'order_count']
            if 'revenue' in df.columns:
                columns.append('total_revenue')
            
            product_metrics.columns = columns
            
            product_metrics = product_metrics.sort_values('total_quantity', ascending=False)
            sort_column = 'total_quantity'
            
        else:  # frequency
            agg_dict = {
                'order_date': 'count'
            }
            if 'revenue' in df.columns:
                agg_dict['revenue'] = 'sum'
            if quantity_col:
                agg_dict[quantity_col] = 'sum'
            
            product_metrics = df.groupby(product_col).agg(agg_dict).reset_index()
            
            columns = [product_col, 'order_frequency']
            if 'revenue' in df.columns:
                columns.append('total_revenue')
            if quantity_col:
                columns.append('total_quantity')
            
            product_metrics.columns = columns
            
            product_metrics = product_metrics.sort_values('order_frequency', ascending=False)
            sort_column = 'order_frequency'
        
        # Get top N products
        top_products = product_metrics.head(request.top_n)
        
        # Calculate additional insights
        total_products = len(product_metrics)
        market_share = (top_products[sort_column].sum() / product_metrics[sort_column].sum() * 100) if product_metrics[sort_column].sum() > 0 else 0
        
        # Prepare response
        products_list = []
        for _, row in top_products.iterrows():
            product_data = {
                'product': row[product_col],
                'metric_value': float(row[sort_column]),
                'rank': len(products_list) + 1
            }
            
            # Add additional metrics
            if 'total_revenue' in row.index:
                product_data['total_revenue'] = float(row['total_revenue'])
            if 'total_quantity' in row.index:
                product_data['total_quantity'] = float(row['total_quantity'])
            if 'order_count' in row.index:
                product_data['order_count'] = int(row['order_count'])
            if 'order_frequency' in row.index:
                product_data['order_frequency'] = int(row['order_frequency'])
            
            products_list.append(product_data)
        
        return {
            'status': 'success',
            'products': products_list,
            'analysis': {
                'metric_used': request.metric,
                'period_days': request.period_days,
                'total_products_analyzed': total_products,
                'top_n_requested': request.top_n,
                'market_share_percentage': round(market_share, 2),
                'quantity_column_used': quantity_col,
                'data_range': {
                    'start_date': df['order_date'].min().strftime('%Y-%m-%d') if 'order_date' in df.columns else None,
                    'end_date': df['order_date'].max().strftime('%Y-%m-%d') if 'order_date' in df.columns else None
                }
            }
        }
    
    except Exception as e:
        print(f"Error in high demand products analysis: {e}")
        raise HTTPException(status_code=500, detail=f"Error analyzing high demand products: {str(e)}")

# NEW ENDPOINT: Scenario Forecast

@app.get("/api/model-explain")
async def model_explain():
    """
    Returns feature importances for the current LightGBM model.
    """
    global loaded_model
    try:
        if loaded_model is None:
            raise HTTPException(status_code=400, detail="Model not loaded")
        from src.models.forecast import get_feature_importances
        importances = get_feature_importances(loaded_model)
        return {"importances": importances}
    except Exception as e:
        print(f"Error in model explainability endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error in model explainability: {str(e)}")

@app.post("/api/scenario-forecast")
async def scenario_forecast(request: ScenarioForecastRequest):
    """
    Generate a scenario-adjusted forecast using the loaded LightGBM model.
    """
    global loaded_model, parsed_dataset_cache, model_features
    try:
        if loaded_model is None or parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="Model or dataset not loaded")

        # Use cached preprocessed data
        df = parsed_dataset_cache
        df_features = prepare_features_for_prediction(df)

        # Generate forecast data for requested days and start_date
        forecast_days = request.days
        # Default to the next day after the latest date in the dataset
        if request.start_date:
            start_date = request.start_date
        else:
            latest_date = df['order_date'].iloc[-1]
            start_date = (latest_date + timedelta(days=1)).strftime('%Y-%m-%d')
        forecast_df, future_dates = generate_forecast_data(df, df_features, forecast_days, start_date)

        # Apply scenario using the utility function
        from src.models.forecast import simulate_scenario_forecast
        scenario_preds = simulate_scenario_forecast(loaded_model, forecast_df, request.scenario)

        forecast_dates = [date.strftime('%Y-%m-%d') for date in future_dates]

        return {
            'labels': forecast_dates,
            'values': scenario_preds.tolist(),
            'feature_count': forecast_df.shape[1],
            'features_used': forecast_df.columns.tolist()[:10],
            'scenario_applied': request.scenario
        }
    except Exception as e:
        print(f"Error during scenario forecast: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error during scenario forecast: {str(e)}")

# NEW ENDPOINT: Monthly Peak Demand
@app.get("/api/monthly-peak-demand")
async def get_monthly_peak_demand():
    """Get monthly peak demand with default parameters"""
    try:
        if loaded_dataset is None:
            raise HTTPException(status_code=400, detail="No dataset loaded")
        
        # Use default parameters
        request = MonthlyPeakRequest()
        return await analyze_monthly_peak_demand(request)
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing monthly peak demand: {str(e)}")

@app.post("/api/monthly-peak-demand")
async def analyze_monthly_peak_demand(request: MonthlyPeakRequest):
    """Analyze monthly peak demand patterns"""
    try:
        if loaded_dataset is None:
            raise HTTPException(status_code=400, detail="No dataset loaded")
        
        df = loaded_dataset.copy()
        
        # Parse dates
        if 'order_date' not in df.columns:
            raise HTTPException(status_code=400, detail="No order_date column found in dataset")
        
        
        # Filter by months back
        if request.months_back > 0:
            cutoff_date = df['order_date'].max() - timedelta(days=request.months_back * 30)
            df = df[df['order_date'] >= cutoff_date]
        
        # Add month-year column
        df['month_year'] = df['order_date'].dt.to_period('M')
        
        # Get quantity column name
        quantity_col = get_quantity_column_name(df)
        
        # Aggregate by month based on requested metric
        if request.aggregate_by == "revenue" and 'revenue' in df.columns:
            agg_dict = {
                'revenue': ['sum', 'mean', 'count']
            }
            if quantity_col:
                agg_dict[quantity_col] = 'sum'
            
            monthly_data = df.groupby('month_year').agg(agg_dict).reset_index()
            
            columns = ['month_year', 'total_revenue', 'avg_revenue', 'order_count']
            if quantity_col:
                columns.append('total_quantity')
            
            monthly_data.columns = columns
            primary_metric = 'total_revenue'
            
        elif request.aggregate_by == "quantity" and quantity_col:
            agg_dict = {
                quantity_col: ['sum', 'mean', 'count']
            }
            if 'revenue' in df.columns:
                agg_dict['revenue'] = 'sum'
            
            monthly_data = df.groupby('month_year').agg(agg_dict).reset_index()
            
            columns = ['month_year', 'total_quantity', 'avg_quantity', 'order_count']
            if 'revenue' in df.columns:
                columns.append('total_revenue')
            
            monthly_data.columns = columns
            primary_metric = 'total_quantity'
            
        else:  # orders
            agg_dict = {
                'order_date': 'count'
            }
            if 'revenue' in df.columns:
                agg_dict['revenue'] = 'sum'
            if quantity_col:
                agg_dict[quantity_col] = 'sum'
            
            monthly_data = df.groupby('month_year').agg(agg_dict).reset_index()
            
            columns = ['month_year', 'order_count']
            if 'revenue' in df.columns:
                columns.append('total_revenue')
            if quantity_col:
                columns.append('total_quantity')
            
            monthly_data.columns = columns
            primary_metric = 'order_count'
        
        # Sort by month_year
        monthly_data = monthly_data.sort_values('month_year')
        
        # Find peak month
        peak_month_idx = monthly_data[primary_metric].idxmax()
        peak_month = monthly_data.loc[peak_month_idx]
        
        # Calculate trends
        monthly_values = monthly_data[primary_metric].values
        if len(monthly_values) > 1:
            # Simple trend calculation
            x = np.arange(len(monthly_values))
            slope = np.polyfit(x, monthly_values, 1)[0]
            trend = "increasing" if slope > 0 else "decreasing"
            trend_strength = abs(slope)
        else:
            trend = "insufficient_data"
            trend_strength = 0
        
        # Calculate seasonal patterns
        monthly_data['month_name'] = monthly_data['month_year'].dt.strftime('%B')
        monthly_data['year'] = monthly_data['month_year'].dt.year
        
        # Group by month name to find seasonal peaks
        seasonal_analysis = monthly_data.groupby('month_name')[primary_metric].agg(['mean', 'std', 'count']).reset_index()
        seasonal_analysis = seasonal_analysis.sort_values('mean', ascending=False)
        
        # Prepare monthly data for response
        monthly_list = []
        for _, row in monthly_data.iterrows():
            month_data = {
                'month_year': str(row['month_year']),
                'month_name': row['month_name'],
                'year': int(row['year']),
                'primary_metric_value': float(row[primary_metric]),
                'is_peak': row.name == peak_month_idx
            }
            
            # Add additional metrics
            if 'total_revenue' in row.index:
                month_data['total_revenue'] = float(row['total_revenue'])
            if 'total_quantity' in row.index:
                month_data['total_quantity'] = float(row['total_quantity'])
            if 'order_count' in row.index:
                month_data['order_count'] = int(row['order_count'])
            if 'avg_revenue' in row.index:
                month_data['avg_revenue'] = float(row['avg_revenue'])
            if 'avg_quantity' in row.index:
                month_data['avg_quantity'] = float(row['avg_quantity'])
            
            monthly_list.append(month_data)
        
        # Prepare seasonal insights
        seasonal_insights = []
        for _, row in seasonal_analysis.head(12).iterrows():
            seasonal_insights.append({
                'month': row['month_name'],
                'avg_value': float(row['mean']),
                'std_dev': float(row['std']) if not pd.isna(row['std']) else 0,
                'data_points': int(row['count'])
            })
        
        return {
            'status': 'success',
            'monthly_data': monthly_list,
            'peak_analysis': {
                'peak_month': str(peak_month['month_year']),
                'peak_value': float(peak_month[primary_metric]),
                'peak_month_name': peak_month['month_name'],
                'peak_year': int(peak_month['year'])
            },
            'trend_analysis': {
                'overall_trend': trend,
                'trend_strength': float(trend_strength),
                'total_months_analyzed': len(monthly_data)
            },
            'seasonal_insights': seasonal_insights,
            'summary': {
                'metric_used': request.aggregate_by,
                'quantity_column_used': quantity_col,
                'months_analyzed': len(monthly_data),
                'date_range': {
                    'start': str(monthly_data['month_year'].min()),
                    'end': str(monthly_data['month_year'].max())
                },
                'total_value': float(monthly_data[primary_metric].sum()),
                'avg_monthly_value': float(monthly_data[primary_metric].mean()),
                'highest_month': str(monthly_data.loc[monthly_data[primary_metric].idxmax()]['month_year']),
                'lowest_month': str(monthly_data.loc[monthly_data[primary_metric].idxmin()]['month_year'])
            }
        }
    
    except Exception as e:
        print(f"Error in monthly peak demand analysis: {e}")
        raise HTTPException(status_code=500, detail=f"Error analyzing monthly peak demand: {str(e)}")



@app.post("/api/load-dataset")
async def load_dataset(request: LoadDatasetRequest):
    """Load dataset and update cache"""
    global loaded_dataset, historical_data, parsed_dataset_cache, last_dataset_hash
    
    try:
        data_path = DATA_PATH if request.data_path == "DATA_PATH" else request.data_path
        
        if not os.path.exists(data_path):
            raise HTTPException(status_code=404, detail=f"Dataset file not found at {data_path}")
        
        # Load data
        file_extension = os.path.splitext(data_path)[1].lower()
        
        if file_extension == '.csv':
            loaded_dataset = pd.read_csv(data_path)
        elif file_extension == '.json':
            loaded_dataset = pd.read_json(data_path)
        elif file_extension in ['.xlsx', '.xls']:
            loaded_dataset = pd.read_excel(data_path)
        elif file_extension == '.parquet':
            loaded_dataset = pd.read_parquet(data_path)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported file format: {file_extension}")
        
        # Update cache
        parsed_dataset_cache = preprocess_dataset_once(loaded_dataset)
        last_dataset_hash = hash(str(loaded_dataset.shape))
        
        # Convert to historical data format
        historical_data = prepare_historical_data(parsed_dataset_cache)
        
        return {
            'status': 'success',
            'message': f'Dataset loaded successfully from {data_path}',
            'data': historical_data[:100],
            'total_records': len(historical_data),
            'shape': list(loaded_dataset.shape),
            'columns': list(loaded_dataset.columns)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading dataset: {str(e)}")

@app.post("/api/load-model")
async def load_model(request: LoadModelRequest):
    """Load the pickle model"""
    global loaded_model, model_features
    
    try:
        model_path = os.path.join(MODEL_PATH, request.model_path)
        
        # Check if model file exists
        if not os.path.exists(model_path):
            raise HTTPException(status_code=404, detail=f"Model file not found at {model_path}")
        
        # Load the model
        loaded_model = joblib.load(model_path)
        
        # Get model features
        if hasattr(loaded_model, 'feature_name_'):
            model_features = loaded_model.feature_name_
        elif hasattr(loaded_model, 'feature_names_in_'):
            model_features = loaded_model.feature_names_in_
        
        model_type = type(loaded_model).__name__
        
        return {
            'status': 'success',
            'message': f'Model loaded successfully from {model_path}',
            'model_type': model_type,
            'model_info': get_model_info(loaded_model)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading model: {str(e)}")

@app.post("/api/predict")
async def predict(request: PredictRequest):
    """Optimized predict endpoint"""
    global loaded_model, parsed_dataset_cache, model_features
    
    try:
        if loaded_model is None or parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="Model or dataset not loaded")
        
        # Use cached preprocessed data
        df = parsed_dataset_cache
        
        # Prepare features (data is already feature-engineered)
        df_features = prepare_features_for_prediction(df)
        
        # Generate forecast data
        forecast_df, future_dates = generate_forecast_data(
            df, df_features, request.forecast_days, request.start_date
        )
        
        print(f"Final forecast data shape: {forecast_df.shape}")
        
        # Make predictions
        predictions = loaded_model.predict(forecast_df)
        
        # Calculate confidence intervals
        confidence_upper, confidence_lower = calculate_confidence_intervals(
            predictions, request.model_params.get('confidence_interval', 0.95)
        )
        
        # Get model performance metrics
        metrics = calculate_model_metrics() if request.use_historical_data else None
        
        # Get recent historical values for display
        recent_historical = get_recent_historical_values() if request.use_historical_data else None
        
        return {
            'status': 'success',
            'predictions': predictions.tolist(),
            'dates': [date.strftime('%Y-%m-%d') for date in future_dates],
            'confidence_upper': confidence_upper,
            'confidence_lower': confidence_lower,
            'historical_values': recent_historical,
            'metrics': metrics,
            'model_type': type(loaded_model).__name__,
            'feature_count': forecast_df.shape[1],
            'features_used': forecast_df.columns.tolist()[:10]
        }
        
    except Exception as e:
        print(f"Error during forecast generation: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating predictions: {str(e)}")

@app.get("/api/model-metrics")
async def retrain_model(request: RetrainRequest):
    import logging
    from datetime import datetime
    import os
    retrain_log_path = os.path.join("logs", "retrain_events.log")
    def log_retrain_event(model_version=None):
        os.makedirs("logs", exist_ok=True)
        with open(retrain_log_path, "a") as f:
            f.write(f"Retrain event: {datetime.now().isoformat()} | Version: {model_version or 'N/A'}\n")
    """Retrain the model with updated parameters"""
    global loaded_model, loaded_dataset
    
    try:
        if loaded_dataset is None:
            raise HTTPException(status_code=400, detail="No dataset loaded for retraining")
        
        # Prepare training data
        X_train, y_train = prepare_training_data(loaded_dataset, request.use_latest_data)
        
        # Retrain the model
        if hasattr(loaded_model, 'fit'):
            loaded_model.fit(X_train, y_train)
        else:
            raise HTTPException(status_code=400, detail="Model does not support retraining")
        
        # Save retrained model if requested
        model_path = None
        if request.save_model:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            model_path = os.path.join(MODEL_PATH, f"retrained_model_{timestamp}.pkl")
            
            # Create models directory if it doesn't exist
            os.makedirs(MODEL_PATH, exist_ok=True)
            
            joblib.dump(loaded_model, model_path)
        
        # Calculate new metrics
        new_metrics = calculate_training_metrics(loaded_model, X_train, y_train)
        
        return {
            'status': 'success',
            'message': 'Model retrained successfully',
            'metrics': new_metrics,
            'model_saved': request.save_model,
            'model_path': model_path if request.save_model else None
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retraining model: {str(e)}")

@app.get("/api/model-info")
async def get_model_info_endpoint():
    """Get detailed model information"""
    try:
        if loaded_model is None:
            raise HTTPException(status_code=400, detail="No model loaded")
        
        info = get_model_info(loaded_model)
        
        return {
            'status': 'success',
            'model_info': info,
            'dataset_info': {
                'loaded': loaded_dataset is not None,
                'shape': list(loaded_dataset.shape) if loaded_dataset is not None else None,
                'columns': list(loaded_dataset.columns) if loaded_dataset is not None else None
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting model info: {str(e)}")

@app.get("/api/forecast")
async def get_forecast():
    """Optimized forecast endpoint"""
    try:
        if loaded_model is None or parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="Model or dataset not loaded")
        
        # Use cached preprocessed data
        df = parsed_dataset_cache
        
        # Get latest date (already sorted)
        latest_date = df['order_date'].iloc[-1]  # Much faster than .max()
        start_date = (latest_date + timedelta(days=1)).strftime('%Y-%m-%d')
        
        print(f"📅 Latest date: {latest_date.strftime('%Y-%m-%d')}")
        print(f"📅 Starting forecast from: {start_date}")
        
        # Prepare features (data is already feature-engineered)
        df_features = prepare_features_for_prediction(df)
        
        # Generate forecast data
        forecast_df, future_dates = generate_forecast_data(
            df, df_features, 10, start_date
        )
        
        # Make predictions
        predictions = loaded_model.predict(forecast_df)
        
        # Format dates
        forecast_dates = [date.strftime('%Y-%m-%d') for date in future_dates]
        
        return {
            'labels': forecast_dates,
            'values': predictions.tolist(),
            'feature_count': forecast_df.shape[1],
            'features_used': forecast_df.columns.tolist()[:10]
        }
        
    except Exception as e:
        print(f"Error during forecast generation: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")

def prepare_features_for_prediction(df: pd.DataFrame) -> pd.DataFrame:
    """Optimized feature preparation - assumes data is already processed"""
    try:
        # Only drop text/ID columns that shouldn't be used for prediction
        columns_to_drop = [
            'order_id', 'customer_id', 'product_id', 'product_name', 
            'city', 'category', 'order_date'
        ]
        
        # Only drop columns that actually exist
        columns_to_drop = [col for col in columns_to_drop if col in df.columns]
        df_features = df.drop(columns=columns_to_drop)
        
        # Data should already be numeric from preprocessing
        # Only fill NaN values if they exist
        if df_features.isnull().any().any():
            df_features = df_features.fillna(df_features.median())
        
        return df_features
    
    except Exception as e:
        print(f"Error preparing features: {e}")
        return df

@app.get("/api/high-demand-products")
async def get_high_demand_products():
    """Optimized high demand products analysis"""
    try:
        if parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="No dataset loaded")
        
        # Use cached preprocessed data
        df = parsed_dataset_cache
        
        # Use default parameters
        request = HighDemandRequest()
        
        # Filter by period if specified (data is already sorted)
        if request.period_days > 0:
            cutoff_date = df['order_date'].iloc[-1] - timedelta(days=request.period_days)
            df = df[df['order_date'] >= cutoff_date]
        
        # Rest of the analysis remains the same...
        # [Include the rest of your high demand products logic here]
        
        return {
            'status': 'success',
            'message': 'Using optimized cached data'
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing high demand products: {str(e)}")

def optimized_parse_mixed_dates(date_series):
    """Optimized date parsing using vectorized operations where possible"""
    # Try pandas built-in parsing first (fastest)
    try:
        parsed = pd.to_datetime(date_series, infer_datetime_format=True, errors='coerce')
        invalid_count = parsed.isnull().sum()
        
        if invalid_count == 0:
            print(f"✅ Successfully parsed all {len(date_series)} dates with built-in parser")
            return parsed
        
        print(f"⚠️  Built-in parser failed for {invalid_count} dates, using fallback")
        
        # Use your existing logic only for failed dates
        failed_mask = parsed.isnull()
        failed_dates = date_series[failed_mask]
        
        if len(failed_dates) > 0:
            # Your existing parsing logic for failed dates only
            for idx in failed_dates.index:
                parsed.iloc[idx] = parse_single_date(date_series.iloc[idx])
        
        return parsed
        
    except Exception as e:
        print(f"Error in optimized date parsing: {e}")
        return parse_mixed_dates(date_series)  # Fallback to original

def parse_single_date(date_val):
    """Parse a single date value"""
    if pd.isna(date_val):
        return pd.NaT
    
    date_str = str(date_val).strip()
    
    # Try different date formats
    date_formats = [
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%d',
        '%d-%m-%Y',
        '%m/%d/%Y',
        '%d/%m/%Y',
        '%Y/%m/%d',
    ]
    
    for fmt in date_formats:
        try:
            return pd.to_datetime(date_str, format=fmt)
        except (ValueError, TypeError):
            continue
    
    return pd.NaT


# Helper functions
def prepare_historical_data(df: pd.DataFrame) -> List[Dict]:
    """Convert dataset to historical data format for frontend"""
    try:
        # Handle date column
        date_col = None
        if 'order_date' in df.columns:
            date_col = 'order_date'
        else:
            date_columns = [col for col in df.columns if 'date' in col.lower() or 'time' in col.lower()]
            if date_columns:
                date_col = date_columns[0]
        
        # Handle value column (prefer 'revenue', then any numeric column)
        value_col = None
        if 'revenue' in df.columns:
            value_col = 'revenue'
        else:
            numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
            if numeric_columns:
                value_col = numeric_columns[0]
        
        if not date_col or not value_col:
            return []
        
        # Prepare data with fixed date parsing
        df_clean = df[[date_col, value_col]].copy()
        df_clean[date_col] = parse_mixed_dates(df_clean[date_col])
        df_clean = df_clean.dropna()
        
        # Group by date and aggregate if needed
        df_agg = df_clean.groupby(date_col)[value_col].sum().reset_index()
        df_agg = df_agg.sort_values(date_col)
        
        # Convert to list format
        historical_data = []
        for _, row in df_agg.iterrows():
            historical_data.append({
                'date': row[date_col].strftime('%Y-%m-%d'),
                'value': float(row[value_col])
            })
        
        return historical_data
    
    except Exception as e:
        print(f"Error preparing historical data: {e}")
        return []

def add_feature_engineering(df: pd.DataFrame) -> pd.DataFrame:
    """Add lag and rolling features"""
    try:
        df = df.copy()
        
        # Generate lag and rolling features (if they don't already exist)
        if 'revenue_lag_1' not in df.columns and 'revenue' in df.columns:
            if 'customer_id' in df.columns and 'product_id' in df.columns:
                df['revenue_lag_1'] = df.groupby(['customer_id', 'product_id'])['revenue'].shift(1)
                df['revenue_lag_7'] = df.groupby(['customer_id', 'product_id'])['revenue'].shift(7)
                df['revenue_rolling_mean_7'] = df.groupby(['customer_id', 'product_id'])['revenue'].rolling(window=7, min_periods=1).mean().reset_index(drop=True)
            else:
                df['revenue_lag_1'] = df['revenue'].shift(1)
                df['revenue_lag_7'] = df['revenue'].shift(7)
                df['revenue_rolling_mean_7'] = df['revenue'].rolling(window=7, min_periods=1).mean()
        
        return df
    
    except Exception as e:
        print(f"Error in feature engineering: {e}")
        return df

def prepare_features_for_prediction(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare features for model prediction"""
    try:
        # Only drop text/ID columns that shouldn't be used for prediction
        columns_to_drop = [
            'order_id',        # ID column
            'customer_id',     # ID column  
            'product_id',      # ID column
            'product_name',    # Text column
            'city',           # Text column (we have city_encoded)
            'category',       # Text column (we have category_encoded)
            'order_date'      # Date column (we have year/month/day features)
        ]
        
        # Only drop columns that actually exist
        columns_to_drop = [col for col in columns_to_drop if col in df.columns]
        df_features = df.drop(columns=columns_to_drop)
        
        # Convert all columns to numeric
        for col in df_features.columns:
            df_features[col] = pd.to_numeric(df_features[col], errors='coerce')
        
        # Handle NaN values
        df_features = df_features.fillna(df_features.median())
        
        return df_features
    
    except Exception as e:
        print(f"Error preparing features: {e}")
        return df

def generate_forecast_data(df: pd.DataFrame, df_features: pd.DataFrame, forecast_days: int, start_date: str):
    """Generate forecast data for prediction"""
    try:
        # Parse start date
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        
        # Generate future dates
        future_dates = [start_dt + timedelta(days=i) for i in range(forecast_days)]
        
        # Get the most recent row for forecasting
        latest_data = df_features.iloc[-1].copy()
        
        # Create forecast data
        forecast_rows = []
        for i, future_date in enumerate(future_dates):
            forecast_row = latest_data.copy()
            
            # Update date-based features
            if 'order_year' in df_features.columns:
                forecast_row['order_year'] = future_date.year
            if 'order_month' in df_features.columns:
                forecast_row['order_month'] = future_date.month
            if 'order_day' in df_features.columns:
                forecast_row['order_day'] = future_date.day
            if 'order_day_of_week' in df_features.columns:
                forecast_row['order_day_of_week'] = future_date.weekday()
            if 'quarter' in df_features.columns:
                forecast_row['quarter'] = (future_date.month - 1) // 3 + 1
            if 'is_month_start' in df_features.columns:
                forecast_row['is_month_start'] = 1 if future_date.day == 1 else 0
            if 'is_month_end' in df_features.columns:
                # Check if it's the last day of the month
                next_day = future_date + timedelta(days=1)
                forecast_row['is_month_end'] = 1 if next_day.day == 1 else 0
            if 'is_weekend' in df_features.columns:
                forecast_row['is_weekend'] = 1 if future_date.weekday() >= 5 else 0
            
            forecast_rows.append(forecast_row)
        
        forecast_df = pd.DataFrame(forecast_rows)
        
        # Ensure all data is numeric
        forecast_df = forecast_df.apply(pd.to_numeric, errors='coerce')
        forecast_df = forecast_df.fillna(forecast_df.median())
        
        # Handle feature alignment with model
        if model_features is not None:
            # Align features with model expectations
            missing_features = [f for f in model_features if f not in forecast_df.columns]
            extra_features = [f for f in forecast_df.columns if f not in model_features]
            
            # Add missing features with default values
            for feat in missing_features:
                forecast_df[feat] = 0
            
            # Select only expected features in correct order
            forecast_df = forecast_df.reindex(columns=model_features, fill_value=0)
        
        return forecast_df, future_dates
    
    except Exception as e:
        print(f"Error generating forecast data: {e}")
        raise e

def get_model_info(model) -> Dict:
    """Get information about the loaded model"""
    info = {
        'type': type(model).__name__,
        'has_predict': hasattr(model, 'predict'),
        'has_fit': hasattr(model, 'fit'),
        'has_score': hasattr(model, 'score'),
        'feature_count': getattr(model, 'n_features_', 'Not available')
    }
    
    # Try to get additional model-specific information
    try:
        if hasattr(model, 'get_params'):
            info['parameters'] = str(model.get_params())
        if hasattr(model, 'feature_importances_'):
            info['has_feature_importance'] = True
        if hasattr(model, 'coef_'):
            info['has_coefficients'] = True
        if hasattr(model, 'feature_name_'):
            info['expected_features'] = model.feature_name_
        elif hasattr(model, 'feature_names_in_'):
            info['expected_features'] = list(model.feature_names_in_)
    except Exception as e:
        info['info_error'] = str(e)
    
    return info

def calculate_confidence_intervals(predictions: np.ndarray, confidence_level: float = 0.95):
    """Calculate confidence intervals for predictions"""
    try:
        std_dev = np.std(predictions)
        margin = std_dev * 1.96 * (confidence_level / 0.95)
        
        upper = (predictions + margin).tolist()
        lower = (predictions - margin).tolist()
        
        return upper, lower
    
    except Exception as e:
        print(f"Error calculating confidence intervals: {e}")
        return None, None

def get_recent_historical_values() -> Optional[List[float]]:
    """Get recent historical values for display"""
    if historical_data and len(historical_data) > 0:
        recent = historical_data[-10:]  # Last 10 values
        return [item['value'] for item in recent]
    return None

def calculate_model_metrics() -> Optional[Dict]:
    """Calculate basic model performance metrics"""
    try:
        if not historical_data or len(historical_data) < 20:
            return None
        
        # Use simple validation approach
        recent_values = [item['value'] for item in historical_data[-20:]]
        
        # Calculate basic statistics
        mean_val = np.mean(recent_values)
        std_val = np.std(recent_values)
        
        return {
            'data_points': len(historical_data),
            'recent_mean': float(mean_val),
            'recent_std': float(std_val),
            'trend': 'increasing' if recent_values[-1] > recent_values[0] else 'decreasing'
        }
    
    except Exception as e:
        print(f"Error calculating metrics: {e}")
        return None

def calculate_comprehensive_metrics() -> Optional[Dict]:
    """Calculate comprehensive model metrics"""
    try:
        if not historical_data or len(historical_data) < 30:
            return None
        
        values = [item['value'] for item in historical_data]
        
        # Basic statistics
        metrics = {
            'total_records': len(values),
            'mean_value': float(np.mean(values)),
            'std_value': float(np.std(values)),
            'min_value': float(np.min(values)),
            'max_value': float(np.max(values)),
            'coefficient_of_variation': float(np.std(values) / np.mean(values))
        }
        
        # Time series metrics
        if len(values) > 1:
            # Simple trend calculation
            x = np.arange(len(values))
            slope = np.polyfit(x, values, 1)[0]
            metrics['trend_slope'] = float(slope)
            metrics['trend_direction'] = 'increasing' if slope > 0 else 'decreasing'
        
        return metrics
    
    except Exception as e:
        print(f"Error calculating comprehensive metrics: {e}")
        return None

def prepare_training_data(df: pd.DataFrame, use_latest_data: bool = True):
    """Prepare training data for model retraining"""
    try:
        # Use the same feature preparation as prediction
        df_processed = add_feature_engineering(df)
        df_features = prepare_features_for_prediction(df_processed)
        
        if df_features.empty or df_features.shape[1] < 2:
            raise ValueError("Insufficient features for training")
        
        # Assume last column is target, others are features
        target_col = 'revenue' if 'revenue' in df_features.columns else df_features.columns[-1]
        feature_cols = [col for col in df_features.columns if col != target_col]
        
        if use_latest_data:
            
            cutoff = int(len(df_features) * 0.2)
            df_train = df_features.iloc[cutoff:]
        else:
            df_train = df_features
        
        X = df_train[feature_cols].values
        y = df_train[target_col].values
        
        # Handle missing values
        X = np.nan_to_num(X)
        y = np.nan_to_num(y)
        
        return X, y
    
    except Exception as e:
        print(f"Error preparing training data: {e}")
        raise HTTPException(status_code=500, detail=f"Error preparing training data: {str(e)}")

def calculate_training_metrics(model, X_train: np.ndarray, y_train: np.ndarray) -> Dict:
    """Calculate metrics after training"""
    try:
        # Make predictions on training data
        y_pred = model.predict(X_train)
        
        mse = mean_squared_error(y_train, y_pred)
        mae = mean_absolute_error(y_train, y_pred)
        r2 = r2_score(y_train, y_pred)
        
        return {
            'mse': float(mse),
            'mae': float(mae),
            'r2_score': float(r2),
            'rmse': float(np.sqrt(mse)),
            'training_samples': len(y_train)
        }
    
    except Exception as e:
        print(f"Error calculating training metrics: {e}")
        return {'error': str(e)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)