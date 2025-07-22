from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import joblib
import numpy as np
from datetime import datetime, timedelta
import sys
import os
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import warnings
from collections import defaultdict

from datetime import datetime, timedelta
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
from fastapi import HTTPException
from pydantic import BaseModel
from src.chatbot.service import init_chat_service, close_chat_service, chat_service
from src.chatbot.api import router as chatbot_router
#from google.generativeai import AIModel
import os
import logging
from functools import lru_cache
from typing import Optional

# Initialize logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)



warnings.filterwarnings('ignore')
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

#DATA_PATH = "data/raw/DataCoSupplyChainDataset.csv" 
from src.utils.constants import DATA_PATH, MODEL_PATH

# Initialize chat context


async def run_startup_events():
    await startup_event()
    await init_chat_service(core_dataset=loaded_dataset, historical_data=historical_data)
    logger.info("loaded_dataset: %s", loaded_dataset, "historical_data: %s", historical_data)

app = FastAPI(
    title="ML Supply Chain Forecast API", 
    version="1.0.0",
    on_startup=[run_startup_events],
    on_shutdown=[close_chat_service]
)

# Include the new chatbot router
app.include_router(chatbot_router)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables
loaded_dataset = None
loaded_model = None
model_features = None
historical_data = None
parsed_dataset_cache = None

# Request Models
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

class InventoryAnalysisRequest(BaseModel):
    analysis_days: int = 30
    reorder_threshold_days: int = 5
    stock_buffer_percentage: float = 20.0
    top_n_products: int = 50
    include_forecasted_demand: bool = True


def parse_dates(date_series):
    """Parse mixed Indian/US date formats efficiently"""
    try:
        # Create a copy to avoid modifying original
        dates = date_series.copy()
        parsed_dates = pd.Series(index=dates.index, dtype='datetime64[ns]')
        
        # Define common patterns for Indian and US formats
        date_patterns = [
            # Indian/ISO formats (YYYY-MM-DD)
            '%Y-%m-%d',
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%d %H:%M:%S.%f',
            
            # US formats (MM-DD-YYYY or MM/DD/YYYY)
            '%m-%d-%Y',
            '%m/%d/%Y',
            '%m-%d-%Y %H:%M:%S',
            '%m/%d/%Y %H:%M:%S',
            
            # Alternative formats
            '%d-%m-%Y',
            '%d/%m/%Y',
            '%Y/%m/%d',
            '%d-%m-%Y %H:%M:%S',
            '%d/%m/%Y %H:%M:%S',
        ]
        
        # First, try pandas built-in parsing for the easy cases
        try:
            auto_parsed = pd.to_datetime(dates, infer_datetime_format=True, errors='coerce')
            valid_mask = ~auto_parsed.isnull()
            parsed_dates[valid_mask] = auto_parsed[valid_mask]
            print(f"✅ Auto-parsed {valid_mask.sum()} dates successfully")
        except:
            pass
        
        # Handle remaining unparsed dates
        unparsed_mask = parsed_dates.isnull()
        unparsed_count = unparsed_mask.sum()
        
        if unparsed_count > 0:
            print(f"🔄 Processing {unparsed_count} dates with custom parsing...")
            
            # Try each pattern for unparsed dates
            for pattern in date_patterns:
                if unparsed_mask.sum() == 0:
                    break
                    
                try:
                    # Apply pattern to unparsed dates only
                    unparsed_dates = dates[unparsed_mask]
                    pattern_parsed = pd.to_datetime(unparsed_dates, format=pattern, errors='coerce')
                    pattern_valid = ~pattern_parsed.isnull()
                    
                    if pattern_valid.sum() > 0:
                        # Update parsed_dates for successfully parsed entries
                        parsed_dates[unparsed_dates[pattern_valid].index] = pattern_parsed[pattern_valid]
                        unparsed_mask = parsed_dates.isnull()
                        print(f"  ✅ Pattern '{pattern}' parsed {pattern_valid.sum()} dates")
                        
                except Exception as e:
                    continue
            
            # Final fallback: try to detect and parse ambiguous formats
            remaining_unparsed = unparsed_mask.sum()
            if remaining_unparsed > 0:
                print(f"🔄 Attempting smart parsing for {remaining_unparsed} remaining dates...")
                
                unparsed_dates = dates[unparsed_mask]
                for idx in unparsed_dates.index:
                    date_str = str(unparsed_dates[idx]).strip()
                    
                    # Skip obviously invalid dates
                    if date_str in ['nan', 'NaT', 'None', '']:
                        continue
                    
                    # Try to intelligently detect format
                    try:
                        # If it contains '-' and starts with 4 digits, likely YYYY-MM-DD
                        if '-' in date_str and len(date_str.split('-')[0]) == 4:
                            parsed_date = pd.to_datetime(date_str, format='%Y-%m-%d', errors='coerce')
                            if not pd.isnull(parsed_date):
                                parsed_dates[idx] = parsed_date
                                continue
                        
                        # If it contains '/' and starts with 1-2 digits, likely MM/DD/YYYY
                        if '/' in date_str and len(date_str.split('/')[0]) <= 2:
                            parsed_date = pd.to_datetime(date_str, format='%m/%d/%Y', errors='coerce')
                            if not pd.isnull(parsed_date):
                                parsed_dates[idx] = parsed_date
                                continue
                        
                        # Last resort: let pandas try its best
                        parsed_date = pd.to_datetime(date_str, errors='coerce')
                        if not pd.isnull(parsed_date):
                            parsed_dates[idx] = parsed_date
                            
                    except:
                        continue
        
        # Final statistics
        final_parsed = (~parsed_dates.isnull()).sum()
        final_failed = parsed_dates.isnull().sum()
        
        print(f"📊 Final Results:")
        print(f"  ✅ Successfully parsed: {final_parsed:,} dates")
        print(f"  ❌ Failed to parse: {final_failed:,} dates")
        print(f"  📈 Success rate: {(final_parsed/len(dates)*100):.1f}%")
        
        return parsed_dates
        
    except Exception as e:
        print(f"❌ Critical error in date parsing: {e}")
        # Return original series converted to datetime with coerce
        return pd.to_datetime(date_series, errors='coerce')




def add_feature_engineering(df: pd.DataFrame) -> pd.DataFrame:
    """Add time-based and lag features"""
    try:
        df = df.copy()
        
        # Time-based features
        if 'order_date' in df.columns:
            df['order_year'] = df['order_date'].dt.year
            df['order_month'] = df['order_date'].dt.month
            df['order_day'] = df['order_date'].dt.day
            df['order_day_of_week'] = df['order_date'].dt.dayofweek
            df['quarter'] = df['order_date'].dt.quarter
            df['is_month_start'] = df['order_date'].dt.is_month_start.astype(int)
            df['is_month_end'] = df['order_date'].dt.is_month_end.astype(int)
            df['is_weekend'] = (df['order_date'].dt.dayofweek >= 5).astype(int)
        
        # Lag features for revenue
        if 'revenue' in df.columns:
            groupby_cols = ['customer_id', 'product_id'] if all(col in df.columns for col in ['customer_id', 'product_id']) else None
            
            if groupby_cols:
                df['revenue_lag_1'] = df.groupby(groupby_cols)['revenue'].shift(1)
                df['revenue_lag_7'] = df.groupby(groupby_cols)['revenue'].shift(7)
                df['revenue_rolling_mean_7'] = df.groupby(groupby_cols)['revenue'].rolling(window=7, min_periods=1).mean().reset_index(drop=True)
            else:
                df['revenue_lag_1'] = df['revenue'].shift(1)
                df['revenue_lag_7'] = df['revenue'].shift(7)
                df['revenue_rolling_mean_7'] = df['revenue'].rolling(window=7, min_periods=1).mean()
        
        return df
    
    except Exception as e:
        print(f"Error in feature engineering: {e}")
        return df


def preprocess_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Complete dataset preprocessing pipeline"""
    df_processed = df.copy()
    
    # Parse dates
    if 'order_date' in df_processed.columns:
        print("🔄 Parsing dates...")
        df_processed['order_date'] = parse_dates(df_processed['order_date'])
        
        # Remove invalid dates
        df_processed = df_processed.dropna(subset=['order_date'])
        df_processed = df_processed.sort_values('order_date').reset_index(drop=True)
        print(f"✅ Processed {len(df_processed)} rows")
    
    # Add features
    df_processed = add_feature_engineering(df_processed)
    
    return df_processed


def prepare_features_for_prediction(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare features for model prediction"""
    try:
        # Drop non-predictive columns
        columns_to_drop = [
            'order_id', 'customer_id', 'product_id', 'product_name',
            'city', 'category', 'order_date'
        ]
        
        columns_to_drop = [col for col in columns_to_drop if col in df.columns]
        df_features = df.drop(columns=columns_to_drop)
        
        # Convert to numeric and handle NaN
        for col in df_features.columns:
            df_features[col] = pd.to_numeric(df_features[col], errors='coerce')
        
        df_features = df_features.fillna(df_features.median())
        
        return df_features
    
    except Exception as e:
        print(f"Error preparing features: {e}")
        return df


def generate_forecast_data(df: pd.DataFrame, df_features: pd.DataFrame, forecast_days: int, start_date: str):
    """Generate forecast data for prediction"""
    try:
        start_dt = datetime.strptime(start_date, '%Y-%m-%d')
        future_dates = [start_dt + timedelta(days=i) for i in range(forecast_days)]
        
        # Get the most recent row as template
        latest_data = df_features.iloc[-1].copy()
        
        forecast_rows = []
        for future_date in future_dates:
            forecast_row = latest_data.copy()
            
            # Update date-based features
            date_features = {
                'order_year': future_date.year,
                'order_month': future_date.month,
                'order_day': future_date.day,
                'order_day_of_week': future_date.weekday(),
                'quarter': (future_date.month - 1) // 3 + 1,
                'is_month_start': 1 if future_date.day == 1 else 0,
                'is_month_end': 1 if (future_date + timedelta(days=1)).day == 1 else 0,
                'is_weekend': 1 if future_date.weekday() >= 5 else 0
            }
            
            for feature, value in date_features.items():
                if feature in df_features.columns:
                    forecast_row[feature] = value
            
            forecast_rows.append(forecast_row)
        
        forecast_df = pd.DataFrame(forecast_rows)
        
        # Ensure numeric data
        forecast_df = forecast_df.apply(pd.to_numeric, errors='coerce')
        forecast_df = forecast_df.fillna(forecast_df.median())
        
        # Align with model features if available
        if model_features is not None:
            missing_features = [f for f in model_features if f not in forecast_df.columns]
            for feat in missing_features:
                forecast_df[feat] = 0
            forecast_df = forecast_df.reindex(columns=model_features, fill_value=0)
        
        return forecast_df, future_dates
    
    except Exception as e:
        print(f"Error generating forecast data: {e}")
        raise e


def prepare_historical_data(df: pd.DataFrame) -> List[Dict]:
    """Convert dataset to historical data format"""
    try:
        # Find date and value columns
        date_col = 'order_date' if 'order_date' in df.columns else None
        value_col = 'revenue' if 'revenue' in df.columns else None
        
        if not date_col or not value_col:
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            value_col = numeric_cols[0] if numeric_cols else None
        
        if not date_col or not value_col:
            return []
        
        # Aggregate by date
        df_agg = df.groupby(date_col)[value_col].sum().reset_index()
        df_agg = df_agg.sort_values(date_col)
        
        return [
            {
                'date': row[date_col].strftime('%Y-%m-%d'),
                'value': float(row[value_col])
            }
            for _, row in df_agg.iterrows()
        ]
    
    except Exception as e:
        print(f"Error preparing historical data: {e}")
        return []


def calculate_confidence_intervals(predictions: np.ndarray, confidence_level: float = 0.95):
    """Calculate confidence intervals for predictions"""
    try:
        std_dev = np.std(predictions)
        margin = std_dev * 1.96 * (confidence_level / 0.95)
        
        return (predictions + margin).tolist(), (predictions - margin).tolist()
    
    except Exception as e:
        print(f"Error calculating confidence intervals: {e}")
        return None, None


def calculate_metrics(actual: np.ndarray, predicted: np.ndarray) -> Dict:
    """Calculate standard forecast metrics"""
    try:
        mae = float(mean_absolute_error(actual, predicted))
        rmse = float(np.sqrt(mean_squared_error(actual, predicted)))
        
        # WAPE (Weighted Absolute Percentage Error)
        wape = np.sum(np.abs(actual - predicted)) / np.sum(actual) * 100
        wape = float(wape) if not np.isnan(wape) else 0
        
        # Bias
        bias = float(np.mean(predicted - actual))
        
        # Accuracy
        accuracy = 100 - wape if wape <= 100 else 0
        
        return {
            'mae': mae,
            'rmse': rmse,
            'wape': wape,
            'bias': bias,
            'accuracy_pct': float(accuracy)
        }
    
    except Exception as e:
        print(f"Error calculating metrics: {e}")
        return {}


def get_model_info(model) -> Dict:
    """Get model information"""
    info = {
        'type': type(model).__name__,
        'has_predict': hasattr(model, 'predict'),
        'has_fit': hasattr(model, 'fit'),
        'feature_count': getattr(model, 'n_features_', 'Not available')
    }
    
    try:
        if hasattr(model, 'feature_name_'):
            info['expected_features'] = model.feature_name_
        elif hasattr(model, 'feature_names_in_'):
            info['expected_features'] = list(model.feature_names_in_)
        if hasattr(model, 'get_params'):
            info['parameters'] = str(model.get_params())
    except Exception as e:
        info['info_error'] = str(e)
    
    return info

@app.on_event("startup")
async def startup_event():
    """Load model and dataset on startup"""
    global loaded_model, loaded_dataset, model_features, historical_data, parsed_dataset_cache
    
    try:
        # Load model
        model_path = os.path.join(MODEL_PATH, "supply_chain_model.pkl") or "models/supply_chain_model.pkl"
        if os.path.exists(model_path):
            loaded_model = joblib.load(model_path)
            print(f"✅ Model loaded from {model_path}")
            
            # Get model features
            if hasattr(loaded_model, 'feature_name_'):
                model_features = loaded_model.feature_name_
            elif hasattr(loaded_model, 'feature_names_in_'):
                model_features = loaded_model.feature_names_in_
        else:
            print(f"⚠️ Model not found at {model_path}")
        
        # Load and preprocess dataset
        print(f"🔄 Looking for dataset at: {DATA_PATH}")
        if os.path.exists(DATA_PATH):
            print("🔄 Loading dataset...")
            loaded_dataset = pd.read_csv(DATA_PATH)
            print(f"✅ Dataset loaded: {loaded_dataset.shape}")
            print(f"📊 Dataset columns: {list(loaded_dataset.columns)}")
            
            # Preprocess dataset
            print("🔄 Preprocessing dataset...")
            parsed_dataset_cache = preprocess_dataset(loaded_dataset)
            print(f"✅ Dataset preprocessed: {parsed_dataset_cache.shape}")
            
            # Prepare historical data
            print("🔄 Preparing historical data...")
            historical_data = prepare_historical_data(parsed_dataset_cache)
            print(f"✅ Historical data prepared: {len(historical_data)} points")
        else:
            print(f"❌ Dataset not found at {DATA_PATH}")
            print(f"📁 Current working directory: {os.getcwd()}")
            print(f"📁 Files in current directory: {os.listdir('.')}")
            
            # Try to find the dataset in common locations
            common_paths = [
                "./data/processed/dataset.csv",
            ]
            
            for path in common_paths:
                if os.path.exists(path):
                    print(f"📁 Found dataset at alternative path: {path}")
                    loaded_dataset = pd.read_csv(path)
                    parsed_dataset_cache = preprocess_dataset(loaded_dataset)
                    historical_data = prepare_historical_data(parsed_dataset_cache)
                    print(f"✅ Dataset loaded from {path}: {loaded_dataset.shape}")
                    break
        
    except Exception as e:
        print(f"❌ Startup error: {e}")
        import traceback
        traceback.print_exc()


@app.post("/api/load-dataset")
async def load_dataset(request: LoadDatasetRequest):
    """Load dataset"""
    global loaded_dataset, historical_data, parsed_dataset_cache
    
    try:
        data_path = DATA_PATH if request.data_path == "DATA_PATH" else request.data_path
        
        if not os.path.exists(data_path):
            raise HTTPException(status_code=404, detail=f"Dataset not found: {data_path}")
        
        # Load based on file extension
        file_ext = os.path.splitext(data_path)[1].lower()
        
        if file_ext == '.csv':
            loaded_dataset = pd.read_csv(data_path)
        elif file_ext == '.json':
            loaded_dataset = pd.read_json(data_path)
        elif file_ext in ['.xlsx', '.xls']:
            loaded_dataset = pd.read_excel(data_path)
        elif file_ext == '.parquet':
            loaded_dataset = pd.read_parquet(data_path)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported format: {file_ext}")
        
        # Preprocess
        parsed_dataset_cache = preprocess_dataset(loaded_dataset)
        historical_data = prepare_historical_data(parsed_dataset_cache)
        
        return {
            'status': 'success',
            'message': f'Dataset loaded from {data_path}',
            'data': historical_data[:100],
            'total_records': len(historical_data),
            'shape': list(loaded_dataset.shape),
            'columns': list(loaded_dataset.columns)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading dataset: {str(e)}")


@app.post("/api/load-model")
async def load_model(request: LoadModelRequest):
    """Load model"""
    global loaded_model, model_features
    
    try:
        model_path = os.path.join(MODEL_PATH, request.model_path)
        
        if not os.path.exists(model_path):
            raise HTTPException(status_code=404, detail=f"Model not found: {model_path}")
        
        loaded_model = joblib.load(model_path)
        
        # Get model features
        if hasattr(loaded_model, 'feature_name_'):
            model_features = loaded_model.feature_name_
        elif hasattr(loaded_model, 'feature_names_in_'):
            model_features = loaded_model.feature_names_in_
        
        return {
            'status': 'success',
            'message': f'Model loaded from {model_path}',
            'model_type': type(loaded_model).__name__,
            'model_info': get_model_info(loaded_model)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading model: {str(e)}")


@app.post("/api/predict")
async def predict(request: PredictRequest):
    """Generate predictions"""
    global loaded_model, parsed_dataset_cache, model_features
    
    try:
        if loaded_model is None or parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="Model or dataset not loaded")
        
        df = parsed_dataset_cache
        df_features = prepare_features_for_prediction(df)
        
        # Generate forecast
        forecast_df, future_dates = generate_forecast_data(
            df, df_features, request.forecast_days, request.start_date
        )
        
        predictions = loaded_model.predict(forecast_df)
        
        # Calculate confidence intervals
        confidence_upper, confidence_lower = calculate_confidence_intervals(
            predictions, request.model_params.get('confidence_interval', 0.95)
        )
        
        return {
            'status': 'success',
            'predictions': predictions.tolist(),
            'dates': [date.strftime('%Y-%m-%d') for date in future_dates],
            'confidence_upper': confidence_upper,
            'confidence_lower': confidence_lower,
            'model_type': type(loaded_model).__name__,
            'feature_count': forecast_df.shape[1]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating predictions: {str(e)}")


@app.get("/api/forecast")
async def get_forecast():
    """Get basic forecast"""
    try:
        if loaded_model is None or parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="Model or dataset not loaded")
        
        df = parsed_dataset_cache
        latest_date = df['order_date'].iloc[-1]
        start_date = (latest_date + timedelta(days=1)).strftime('%Y-%m-%d')
        
        df_features = prepare_features_for_prediction(df)
        forecast_df, future_dates = generate_forecast_data(df, df_features, 10, start_date)
        
        predictions = loaded_model.predict(forecast_df)
        
        return {
            'labels': [date.strftime('%Y-%m-%d') for date in future_dates],
            'values': predictions.tolist(),
            'feature_count': forecast_df.shape[1]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating forecast: {str(e)}")


@app.get("/api/model-info")
async def get_model_info_endpoint():
    """Get model information"""
    try:
        if loaded_model is None:
            raise HTTPException(status_code=400, detail="No model loaded")
        
        return {
            'status': 'success',
            'model_info': get_model_info(loaded_model),
            'dataset_info': {
                'loaded': loaded_dataset is not None,
                'shape': list(loaded_dataset.shape) if loaded_dataset is not None else None,
                'columns': list(loaded_dataset.columns) if loaded_dataset is not None else None
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting model info: {str(e)}")

# Enhanced confidence intervals calculation
def calculate_confidence_intervals(predictions: np.ndarray, residuals: np.ndarray, confidence_level: float = 0.95) -> Tuple[np.ndarray, np.ndarray]:
    """
    Calculate confidence intervals for forecasts based on historical residuals
    """
    if len(residuals) == 0:
        # Fallback if no residuals available
        std_error = np.std(predictions) * 0.1
        margin = 1.96 * std_error  # 95% confidence interval
        return predictions + margin, predictions - margin
    
    # Calculate standard error from residuals
    std_error = np.std(residuals)
    
    # Z-score for confidence level
    z_score = 1.96 if confidence_level == 0.95 else 2.576 if confidence_level == 0.99 else 1.645
    
    # Calculate margin of error
    margin = z_score * std_error
    
    # Apply increasing uncertainty for future predictions
    uncertainty_growth = np.linspace(1.0, 1.5, len(predictions))
    adjusted_margin = margin * uncertainty_growth
    
    upper_bound = predictions + adjusted_margin
    lower_bound = predictions - adjusted_margin
    
    return upper_bound, lower_bound

# Request models
class ForecastVsActualRequest(BaseModel):
    historical_days: int = 60
    forecast_days: int = 30
    start_date: Optional[str] = None
    confidence_level: float = 0.95
    
    # Add chat context to API responses
    async def process_with_chat_context(self, response: Dict) -> Dict:
        """Process forecast data and update chat context"""
        if response.get('annotations'):
            chat_context.update_api_context(response, 'forecast-vs-actual')
        return response

class ForecastByCategoryRequest(BaseModel):
    category_type: str = "product"  # product, city, category
    forecast_days: int = 30
    top_n: int = 20
    start_date: Optional[str] = None

def handle_chat_response(request, chat_context, response_text):
    """Helper function to handle chat response formatting and logging"""
    try:
        # Add AI response to chat history
        chat_context.add_message('bot', response_text)
        
        # Log the interaction
        logger.info(f"Chat interaction - User: {request.message[:50]}... Response: {response_text[:50]}...")
        
        return {
            "response": response_text,
            "timestamp": datetime.now().isoformat(),
            "context_summary": chat_context.get_context_summary()
        }
    except HTTPException as e:
        logger.error(f"Chat endpoint validation error: {e.detail}")
        raise e
    except Exception as e:
        logger.error(f"Chat endpoint error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

# Request models for forecast endpoints

class DemandHeatmapRequest(BaseModel):
    x_dimension: str = "date"  # date, day_of_week, month
    y_dimension: str = "product"  # product, city, category
    days_back: int = 90
    forecast_days: int = 30
    aggregation: str = "sum"  # sum, mean, max

class RollingErrorMetricsRequest(BaseModel):
    window_size: int = 7
    days_back: int = 90
    metrics: List[str] = ["mae", "rmse", "wape", "bias"]

class ForecastAccuracyTableRequest(BaseModel):
    period_type: str = "daily"  # daily, weekly, monthly
    days_back: int = 30
    forecast_days: int = 30

@app.get("/api/forecast-vs-actual")
async def get_forecast_vs_actual(
    historical_days: int = 60,
    forecast_days: int = 30,
    start_date: Optional[str] = None,
    confidence_level: float = 0.95
):
    """
    Returns historical data + forecast with confidence intervals
    """
    try:
        # Fix: Use the correct global variable
        if parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="No data loaded")
        
        df = parsed_dataset_cache.copy()
        
        # Convert to the expected format for the rest of the function
        # Assuming your dataset has 'order_date' and 'revenue' columns
        if 'order_date' in df.columns and 'revenue' in df.columns:
            # Create the expected format
            df['date'] = df['order_date'].dt.strftime('%Y-%m-%d')
            df['total_demand'] = df['revenue']
        else:
            raise HTTPException(status_code=400, detail="Dataset must contain 'order_date' and 'revenue' columns")
        
        # Parse start date
        if start_date:
            forecast_start = pd.to_datetime(start_date)
        else:
            forecast_start = pd.to_datetime(df['date'].max()) + timedelta(days=1)
        
        # Get historical data
        historical_end = forecast_start - timedelta(days=1)
        historical_start = historical_end - timedelta(days=historical_days)
        
        historical_data = df[
            (pd.to_datetime(df['date']) >= historical_start) & 
            (pd.to_datetime(df['date']) <= historical_end)
        ].copy()
        
        # Rest of the function remains the same...
        # [Include the rest of your original function logic here]
        
        # Aggregate historical data by date
        historical_agg = historical_data.groupby('date')['total_demand'].sum().reset_index()
        historical_agg = historical_agg.sort_values('date')
        
        # Generate forecast dates
        forecast_dates = pd.date_range(
            start=forecast_start,
            periods=forecast_days,
            freq='D'
        )
        
        # Generate forecast values (enhanced algorithm)
        if len(historical_agg) > 0:
            recent_values = historical_agg['total_demand'].tail(14).values
            base_trend = np.mean(recent_values)
            
            # Calculate seasonal patterns
            seasonal_component = np.sin(np.arange(forecast_days) * 2 * np.pi / 7) * (base_trend * 0.15)
            growth_component = np.arange(forecast_days) * (base_trend * 0.02 / 30)
            noise_component = np.random.normal(0, base_trend * 0.05, forecast_days)
            
            forecast_values = base_trend + seasonal_component + growth_component + noise_component
            forecast_values = np.maximum(forecast_values, base_trend * 0.3)  # Minimum threshold
        else:
            base_value = 2500
            forecast_values = np.random.normal(base_value, base_value * 0.1, forecast_days)
        
        # Calculate confidence intervals
        if len(historical_agg) > 7:
            # Calculate residuals from simple moving average
            historical_values = historical_agg['total_demand'].values
            moving_avg = pd.Series(historical_values).rolling(window=7, min_periods=1).mean()
            residuals = historical_values - moving_avg
            upper_bound, lower_bound = calculate_confidence_intervals(
                forecast_values, residuals, confidence_level
            )
        else:
            margin = forecast_values * 0.15
            upper_bound = forecast_values + margin
            lower_bound = forecast_values - margin
        
        # Find peaks and lows
        peak_idx = np.argmax(forecast_values)
        low_idx = np.argmin(forecast_values)
        
        # Combine historical and forecast data
        combined_dates = list(historical_agg['date'].astype(str)) + [d.strftime('%Y-%m-%d') for d in forecast_dates]
        combined_actual = list(historical_agg['total_demand']) + [None] * forecast_days
        combined_forecast = [None] * len(historical_agg) + list(forecast_values)
        combined_upper = [None] * len(historical_agg) + list(upper_bound)
        combined_lower = [None] * len(historical_agg) + list(lower_bound)
        
        # Create annotations for peaks/lows
        annotations = [
            {
                "date": forecast_dates[peak_idx].strftime('%Y-%m-%d'),
                "value": float(forecast_values[peak_idx]),
                "type": "peak",
                "label": f"Peak: ${forecast_values[peak_idx]:,.0f}"
            },
            {
                "date": forecast_dates[low_idx].strftime('%Y-%m-%d'),
                "value": float(forecast_values[low_idx]),
                "type": "low",
                "label": f"Low: ${forecast_values[low_idx]:,.0f}"
            }
        ]
        
        return {
            "dates": combined_dates,
            "actual_values": combined_actual,
            "forecast_values": combined_forecast,
            "confidence_upper": combined_upper,
            "confidence_lower": combined_lower,
            "annotations": annotations,
            "historical_days": historical_days,
            "forecast_days": forecast_days,
            "confidence_level": confidence_level
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating forecast vs actual: {str(e)}")


@app.get("/api/forecast-by-category")
async def get_forecast_by_category(
    category_type: str = "product",
    forecast_days: int = 30,
    top_n: int = 20,
    start_date: Optional[str] = None
):
    """
    Returns forecasted demand aggregated by category
    """
    try:
        if parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="No data loaded")
        
        df = parsed_dataset_cache.copy()
        
        # Convert to the expected format
        if 'order_date' in df.columns and 'revenue' in df.columns:
            df['date'] = df['order_date'].dt.strftime('%Y-%m-%d')
            df['total_demand'] = df['revenue']
        else:
            raise HTTPException(status_code=400, detail="Dataset must contain 'order_date' and 'revenue' columns")
        
        # Map category_type to actual column names in your dataset
        category_mapping = {
            'product': 'product_name',
            'city': 'city',
            'category': 'category',
            'customer': 'customer_id'
        }
        
        actual_category_col = category_mapping.get(category_type, category_type)
        
        # Validate category type
        if actual_category_col not in df.columns:
            available_categories = [k for k, v in category_mapping.items() if v in df.columns]
            raise HTTPException(
                status_code=400, 
                detail=f"Category type '{category_type}' not found. Available categories: {available_categories}"
            )
        
        # Calculate historical averages by category
        historical_avg = df.groupby(actual_category_col)['revenue'].agg(['mean', 'sum', 'count']).reset_index()
        historical_avg.columns = [actual_category_col, 'historical_avg', 'historical_total', 'historical_count']
        
        # Get top categories by historical demand
        top_categories = historical_avg.nlargest(top_n, 'historical_total')[actual_category_col].tolist()
        
        # Generate forecasts for each category
        forecasts = []
        for category in top_categories:
            category_data = df[df[actual_category_col] == category]['revenue']
            
            if len(category_data) > 0:
                # Calculate forecast based on historical patterns
                recent_avg = category_data.tail(14).mean()
                seasonal_factor = 1 + np.sin(np.arange(forecast_days) * 2 * np.pi / 30) * 0.1
                growth_factor = 1 + (np.arange(forecast_days) * 0.001)
                
                daily_forecast = recent_avg * seasonal_factor * growth_factor
                total_forecast = daily_forecast.sum()
                
                # Calculate growth rate
                if len(category_data) > 30:
                    old_avg = category_data.head(14).mean()
                    growth_rate = ((recent_avg - old_avg) / old_avg) * 100 if old_avg > 0 else 0
                else:
                    growth_rate = 0
                
                forecasts.append({
                    "category": str(category),
                    "total_forecast": float(total_forecast),
                    "daily_average": float(daily_forecast.mean()),
                    "growth_rate": float(growth_rate),
                    "historical_avg": float(historical_avg[historical_avg[actual_category_col] == category]['historical_avg'].iloc[0])
                })
        
        # Sort by total forecast
        forecasts.sort(key=lambda x: x['total_forecast'], reverse=True)
        
        return {
            "category_type": category_type,
            "forecast_days": forecast_days,
            "forecasts": forecasts,
            "total_categories": len(forecasts),
            "total_forecast_sum": sum(f['total_forecast'] for f in forecasts)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating category forecast: {str(e)}")



@app.get("/api/demand-heatmap")
async def get_demand_heatmap(
    x_dimension: str = "date",
    y_dimension: str = "product",
    days_back: int = 90,
    forecast_days: int = 30,
    aggregation: str = "sum"
):
    """
    Returns matrix data for heatmap visualization
    """
    try:
        # ✅ Fixed: Use the correct global variable
        if parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="No data loaded")
        
        df = parsed_dataset_cache.copy()
        
        # Convert to the expected format
        if 'order_date' in df.columns and 'revenue' in df.columns:
            df['date'] = df['order_date'].dt.strftime('%Y-%m-%d')
            df['total_demand'] = df['revenue']
        else:
            raise HTTPException(status_code=400, detail="Dataset must contain 'order_date' and 'revenue' columns")
        
        # Map y_dimension to actual column names
        y_dimension_mapping = {
            'product': 'product_name',
            'city': 'city',
            'category': 'category'
        }
        
        actual_y_col = y_dimension_mapping.get(y_dimension, y_dimension)
        
        # Validate y_dimension
        if actual_y_col not in df.columns:
            available_dims = [k for k, v in y_dimension_mapping.items() if v in df.columns]
            raise HTTPException(
                status_code=400, 
                detail=f"Y dimension '{y_dimension}' not found. Available: {available_dims}"
            )
        
        # Prepare date range
        end_date = pd.to_datetime(df['date'].max())
        start_date = end_date - timedelta(days=days_back)
        
        # Filter historical data
        historical_data = df[
            (pd.to_datetime(df['date']) >= start_date) & 
            (pd.to_datetime(df['date']) <= end_date)
        ].copy()
        
        # Process X dimension
        if x_dimension == "date":
            historical_data['x_value'] = pd.to_datetime(historical_data['date']).dt.strftime('%Y-%m-%d')
        elif x_dimension == "day_of_week":
            historical_data['x_value'] = pd.to_datetime(historical_data['date']).dt.day_name()
        elif x_dimension == "month":
            historical_data['x_value'] = pd.to_datetime(historical_data['date']).dt.strftime('%Y-%m')
        else:
            historical_data['x_value'] = historical_data[x_dimension]
        
        # Aggregate data
        agg_func = aggregation if aggregation in ['sum', 'mean', 'max', 'min'] else 'sum'
        
        pivot_data = historical_data.groupby(['x_value', actual_y_col])['total_demand'].agg(agg_func).reset_index()
        heatmap_matrix = pivot_data.pivot(index=actual_y_col, columns='x_value', values='total_demand')
        
        # Fill NaN values with 0
        heatmap_matrix = heatmap_matrix.fillna(0)
        
        # Get top categories for better visualization
        top_categories = heatmap_matrix.sum(axis=1).nlargest(20).index.tolist()
        heatmap_matrix = heatmap_matrix.loc[top_categories]
        
        # Convert to format suitable for frontend
        heatmap_data = []
        for y_idx, y_val in enumerate(heatmap_matrix.index):
            for x_idx, x_val in enumerate(heatmap_matrix.columns):
                value = heatmap_matrix.loc[y_val, x_val]
                if not pd.isna(value):
                    heatmap_data.append({
                        "x": x_val,
                        "y": y_val,
                        "value": float(value),
                        "x_index": x_idx,
                        "y_index": y_idx
                    })
        
        return {
            "x_dimension": x_dimension,
            "y_dimension": y_dimension,
            "aggregation": aggregation,
            "data": heatmap_data,
            "x_labels": list(heatmap_matrix.columns),
            "y_labels": list(heatmap_matrix.index),
            "min_value": float(heatmap_matrix.min().min()),
            "max_value": float(heatmap_matrix.max().max()),
            "total_points": len(heatmap_data)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating demand heatmap: {str(e)}")

@app.get("/api/rolling-error-metrics")
async def get_rolling_error_metrics(
    window_size: int = 7,
    days_back: int = 90,
    metrics: List[str] = ["mae", "rmse", "wape", "bias"]
):
    """
    Returns time-series of forecast accuracy metrics
    """
    try:
        if parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="No data loaded")
        
        df = parsed_dataset_cache.copy()
        
        # Prepare data - aggregate by date
        daily_data = df.groupby('order_date')['revenue'].sum().reset_index()
        daily_data = daily_data.sort_values('order_date')
        daily_data['date'] = daily_data['order_date'].dt.strftime('%Y-%m-%d')
        
        # Filter to specified period
        end_date = daily_data['order_date'].max()
        start_date = end_date - timedelta(days=days_back)
        # Convert to the expected format
        #if 'order_date' in df.columns and 'revenue' in df.columns:
        #    df['date'] = df['order_date'].dt.strftime('%Y-%m-%d')
        #    df['total_demand'] = df['revenue']
        #else:
        #    raise HTTPException(status_code=400, detail="Dataset must contain 'order_date' and 'revenue' columns")
        
        # Prepare data
        daily_data = df.groupby('date')['total_demand'].sum().reset_index()
        daily_data = daily_data[daily_data['order_date'] >= start_date]
        
        # Calculate rolling forecasts (simple moving average as baseline)
        daily_data['forecast'] = daily_data['revenue'].rolling(window=window_size, min_periods=1).mean().shift(1)
        
        # Remove rows where forecast is NaN
        daily_data = daily_data.dropna(subset=['forecast'])
        
        if len(daily_data) == 0:
            raise HTTPException(status_code=400, detail="Not enough data for rolling metrics")

        # Calculate errors
        daily_data['error'] = daily_data['revenue'] - daily_data['forecast']
        daily_data['abs_error'] = abs(daily_data['error'])
        daily_data['squared_error'] = daily_data['error'] ** 2
        daily_data['abs_pct_error'] = daily_data['abs_error'] / daily_data['revenue'] * 100
        
        # Calculate rolling metrics
        rolling_metrics = []
        
        for i in range(window_size, len(daily_data)):
            window_data = daily_data.iloc[i-window_size:i]
            
            metric_values = {
                "date": daily_data.iloc[i]['date'],
                "actual": float(daily_data.iloc[i]['revenue']),
                "forecast": float(daily_data.iloc[i]['forecast'])
            }
            
            if "mae" in metrics:
                metric_values["mae"] = float(window_data['abs_error'].mean())
            
            if "rmse" in metrics:
                metric_values["rmse"] = float(np.sqrt(window_data['squared_error'].mean()))
            
            if "wape" in metrics:
                wape = (window_data['abs_error'].sum() / window_data['revenue'].sum()) * 100
                metric_values["wape"] = float(wape)
            
            if "bias" in metrics:
                metric_values["bias"] = float(window_data['error'].mean())
            
            rolling_metrics.append(metric_values)
        
        # Calculate summary statistics
        summary_stats = {}
        for metric in metrics:
            if metric in ["mae", "rmse", "wape", "bias"]:
                values = [m[metric] for m in rolling_metrics if metric in m]
                if values:
                    summary_stats[metric] = {
                        "mean": float(np.mean(values)),
                        "std": float(np.std(values)),
                        "min": float(np.min(values)),
                        "max": float(np.max(values))
                    }
        
        return {
            "window_size": window_size,
            "days_back": days_back,
            "metrics": rolling_metrics,
            "summary_stats": summary_stats,
            "total_points": len(rolling_metrics)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error calculating rolling error metrics: {str(e)}")


@app.get("/api/forecast-accuracy-table")
async def get_forecast_accuracy_table(
    period_type: str = "daily",
    days_back: int = 30,
    forecast_days: int = 30
):
    """
    Returns tabular forecast accuracy by period
    """
    try:
        if parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="No data loaded")
        
        df = parsed_dataset_cache.copy()
        
        # Convert to the expected format
        #if 'order_date' in df.columns and 'revenue' in df.columns:
        #    df['date'] = df['order_date'].dt.strftime('%Y-%m-%d')
        #    df['total_demand'] = df['revenue']
        #else:
        #    raise HTTPException(status_code=400, detail="Dataset must contain 'order_date' and 'revenue' columns")
        
        # Prepare data
        daily_data = df.groupby('order_date')['revenue'].sum().reset_index()
        daily_data = daily_data.sort_values('order_date')
        daily_data['date'] = daily_data['order_date'].dt.strftime('%Y-%m-%d')
        
        # Calculate simple forecasts (7-day moving average)
        daily_data['forecast'] = daily_data['revenue'].rolling(window=7, min_periods=1).mean().shift(1)
        daily_data = daily_data.dropna(subset=['forecast'])
        
        # Filter to specified period
        end_date = daily_data['order_date'].max()
        start_date = end_date - timedelta(days=days_back)
        period_data = daily_data[daily_data['order_date'] >= start_date].copy()
        
        # Group by period type
        #period_data['date'] = pd.to_datetime(period_data['date'])
        
        if period_type == "daily":
            period_data['period'] = period_data['order_date'].dt.strftime('%Y-%m-%d')
        elif period_type == "weekly":
            period_data['period'] = period_data['order_date'].dt.strftime('%Y-W%U')
        elif period_type == "monthly":
            period_data['period'] = period_data['order_date'].dt.strftime('%Y-%m')
        else:
            period_data['period'] = period_data['order_date'].dt.strftime('%Y-%m-%d')
        
        # Aggregate by period
        period_agg = period_data.groupby('period').agg({
            'revenue': 'sum',
            'forecast': 'sum'
        }).reset_index()
        
        # Calculate metrics for each period
        accuracy_table = []
        
        for _, row in period_agg.iterrows():
            actual = row['revenue']
            predicted = row['forecast']
            error = actual - predicted
            abs_error = abs(error)
            pct_error = (abs_error / actual) * 100 if actual > 0 else 0
            
            accuracy_table.append({
                "period": row['period'],
                "actual": float(actual),
                "predicted": float(predicted),
                "error": float(error),
                "abs_error": float(abs_error),
                "pct_error": float(pct_error),
                "accuracy": float(100 - pct_error)
            })
        
        # Calculate overall summary
        total_actual = sum(row['actual'] for row in accuracy_table)
        total_predicted = sum(row['predicted'] for row in accuracy_table)
        total_abs_error = sum(row['abs_error'] for row in accuracy_table)
        
        overall_summary = {
            "total_actual": float(total_actual),
            "total_predicted": float(total_predicted),
            "total_error": float(total_actual - total_predicted),
            "mae": float(total_abs_error / len(accuracy_table)) if len(accuracy_table) > 0 else 0,
            "wape": float((total_abs_error / total_actual) * 100) if total_actual > 0 else 0,
            "bias": float((total_actual - total_predicted) / len(accuracy_table)) if len(accuracy_table) > 0 else 0,
            "accuracy": float(100 - ((total_abs_error / total_actual) * 100)) if total_actual > 0 else 0
        }
        
        return {
            "period_type": period_type,
            "days_back": days_back,
            "accuracy_table": accuracy_table,
            "overall_summary": overall_summary,
            "total_periods": len(accuracy_table)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating forecast accuracy table: {str(e)}")



@app.get("/api/inventory-analysis")
async def get_inventory_analysis(
    analysis_days: int = 30,
    reorder_threshold_days: int = 5,
    stock_buffer_percentage: float = 20.0,
    top_n_products: int = 50,
    include_forecasted_demand: bool = True
):
    """
    Comprehensive inventory analysis with stock burn rates, days of supply, and reorder alerts
    """
    try:
        if parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="No data loaded")
        
        df = parsed_dataset_cache.copy()
        
        # Validate required columns
        required_columns = ['product_name', 'order_date', 'order_qty', 'revenue']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            raise HTTPException(
                status_code=400, 
                detail=f"Missing required columns: {missing_columns}"
            )
        
        # Filter to analysis period
        end_date = df['order_date'].max()
        start_date = end_date - timedelta(days=analysis_days)
        analysis_df = df[df['order_date'] >= start_date].copy()
        
        # Calculate inventory metrics by product
        inventory_metrics = []
        
        # Get top products by total quantity sold
        top_products = analysis_df.groupby('product_name')['order_qty'].sum().nlargest(top_n_products).index
        
        for product in top_products:
            product_data = analysis_df[analysis_df['product_name'] == product].copy()
            product_data = product_data.sort_values('order_date')
            
            if len(product_data) == 0:
                continue
            
            # Calculate basic metrics
            total_qty_sold = product_data['order_qty'].sum()
            total_revenue = product_data['revenue'].sum()
            avg_order_size = product_data['order_qty'].mean()
            
            # Calculate burn rate (daily average consumption)
            daily_consumption = product_data.groupby('order_date')['order_qty'].sum()
            burn_rate = daily_consumption.mean()
            burn_rate_std = daily_consumption.std()
            
            # Calculate rolling average demand (7-day window)
            rolling_demand = daily_consumption.rolling(window=7, min_periods=1).mean()
            current_demand_rate = rolling_demand.iloc[-1] if len(rolling_demand) > 0 else burn_rate
            
            # Estimate current stock level (simplified - in real scenario, you'd have actual inventory data)
            # Here we'll estimate based on recent ordering patterns
            recent_orders = product_data.tail(7)['order_qty'].sum()
            estimated_stock = recent_orders * 2  # Assume 2x recent orders as current stock
            
            # Calculate days of supply
            days_of_supply = estimated_stock / current_demand_rate if current_demand_rate > 0 else float('inf')
            
            # Safety stock calculation (considering demand variability)
            safety_stock = (burn_rate_std * 1.65) * 7  # 1.65 = 95% service level, 7 days lead time
            
            # Reorder point calculation
            lead_time_days = 7  # Assume 7 days lead time
            reorder_point = (current_demand_rate * lead_time_days) + safety_stock
            
            # Stock status determination
            if days_of_supply <= reorder_threshold_days:
                stock_status = "CRITICAL"
                priority = 1
            elif days_of_supply <= reorder_threshold_days * 2:
                stock_status = "LOW"
                priority = 2
            elif days_of_supply <= reorder_threshold_days * 3:
                stock_status = "MEDIUM"
                priority = 3
            else:
                stock_status = "HEALTHY"
                priority = 4
            
            # Forecast next 7 days demand if requested
            forecasted_demand = 0
            if include_forecasted_demand:
                # Simple forecast based on trend
                if len(daily_consumption) >= 14:
                    recent_trend = daily_consumption.tail(14).mean()
                    seasonal_factor = 1 + np.sin(np.arange(7) * 2 * np.pi / 7).mean() * 0.1
                    forecasted_demand = recent_trend * seasonal_factor * 7
                else:
                    forecasted_demand = burn_rate * 7
            
            # Calculate velocity (how fast the product moves)
            velocity_score = (total_qty_sold / analysis_days) * (total_revenue / total_qty_sold if total_qty_sold > 0 else 0)
            
            inventory_metrics.append({
                "product_name": product,
                "estimated_stock": float(estimated_stock),
                "days_of_supply": float(days_of_supply),
                "burn_rate": float(burn_rate),
                "burn_rate_std": float(burn_rate_std),
                "current_demand_rate": float(current_demand_rate),
                "safety_stock": float(safety_stock),
                "reorder_point": float(reorder_point),
                "stock_status": stock_status,
                "priority": priority,
                "total_qty_sold": float(total_qty_sold),
                "total_revenue": float(total_revenue),
                "avg_order_size": float(avg_order_size),
                "forecasted_demand_7d": float(forecasted_demand),
                "velocity_score": float(velocity_score),
                "last_order_date": product_data['order_date'].max().strftime('%Y-%m-%d'),
                "order_frequency": len(product_data) / analysis_days
            })
        
        # Sort by priority (critical first) and then by velocity score
        inventory_metrics.sort(key=lambda x: (x['priority'], -x['velocity_score']))
        
        # Calculate summary statistics
        total_products = len(inventory_metrics)
        critical_products = len([p for p in inventory_metrics if p['stock_status'] == 'CRITICAL'])
        low_stock_products = len([p for p in inventory_metrics if p['stock_status'] == 'LOW'])
        healthy_products = len([p for p in inventory_metrics if p['stock_status'] == 'HEALTHY'])
        
        # Calculate aggregate metrics
        total_estimated_stock_value = sum(p['estimated_stock'] * (p['total_revenue'] / p['total_qty_sold']) 
                                        for p in inventory_metrics if p['total_qty_sold'] > 0)
        
        avg_days_of_supply = np.mean([p['days_of_supply'] for p in inventory_metrics 
                                    if p['days_of_supply'] != float('inf')])
        
        # Top reorder alerts (critical and low stock items)
        reorder_alerts = [p for p in inventory_metrics if p['stock_status'] in ['CRITICAL', 'LOW']][:20]
        
        # Stock level trends (for visualization)
        stock_trends = []
        for product in top_products[:10]:  # Top 10 products for trend visualization
            product_data = analysis_df[analysis_df['product_name'] == product]
            daily_sales = product_data.groupby('order_date')['order_qty'].sum().reset_index()
            
            # Calculate cumulative stock depletion (simulated)
            initial_stock = daily_sales['order_qty'].sum() * 1.5  # Assume 1.5x total sales as initial stock
            cumulative_sales = daily_sales['order_qty'].cumsum()
            remaining_stock = initial_stock - cumulative_sales
            
            trend_data = {
                "product_name": product,
                "dates": daily_sales['order_date'].dt.strftime('%Y-%m-%d').tolist(),
                "stock_levels": remaining_stock.tolist(),
                "daily_consumption": daily_sales['order_qty'].tolist()
            }
            stock_trends.append(trend_data)
        
        # Performance KPIs
        kpis = {
            "total_products_monitored": total_products,
            "critical_stock_products": critical_products,
            "low_stock_products": low_stock_products,
            "healthy_stock_products": healthy_products,
            "stockout_risk_percentage": (critical_products / total_products * 100) if total_products > 0 else 0,
            "avg_days_of_supply": float(avg_days_of_supply) if not np.isnan(avg_days_of_supply) else 0,
            "total_estimated_stock_value": float(total_estimated_stock_value),
            "products_needing_reorder": len(reorder_alerts),
            "inventory_turnover_rate": analysis_days / avg_days_of_supply if avg_days_of_supply > 0 else 0
        }
        
        return {
            "analysis_period_days": analysis_days,
            "reorder_threshold_days": reorder_threshold_days,
            "stock_buffer_percentage": stock_buffer_percentage,
            "kpis": kpis,
            "inventory_metrics": inventory_metrics,
            "reorder_alerts": reorder_alerts,
            "stock_trends": stock_trends,
            "summary": {
                "total_products_analyzed": total_products,
                "critical_attention_needed": critical_products + low_stock_products,
                "average_burn_rate": float(np.mean([p['burn_rate'] for p in inventory_metrics])),
                "highest_velocity_product": inventory_metrics[0]['product_name'] if inventory_metrics else None,
                "most_critical_product": next((p['product_name'] for p in inventory_metrics if p['stock_status'] == 'CRITICAL'), None)
            }
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error in inventory analysis: {str(e)}")


@app.get("/api/debug-data")
async def debug_data():
    """Debug endpoint to check data loading"""
    try:
        return {
            "data_loaded": loaded_dataset is not None,
            "processed_data_loaded": parsed_dataset_cache is not None,
            "model_loaded": loaded_model is not None,
            "data_shape": list(loaded_dataset.shape) if loaded_dataset is not None else None,
            "data_columns": list(loaded_dataset.columns) if loaded_dataset is not None else None,
            "processed_data_shape": list(parsed_dataset_cache.shape) if parsed_dataset_cache is not None else None,
            "processed_data_columns": list(parsed_dataset_cache.columns) if parsed_dataset_cache is not None else None,
            "historical_data_points": len(historical_data) if historical_data is not None else 0,
            "data_path": DATA_PATH,
            "model_path": MODEL_PATH
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/api/forecast-enhanced")
async def get_enhanced_forecast(
    days: int = 30,
    start_date: Optional[str] = None,
    confidence_level: float = 0.95,
    include_seasonality: bool = True,
    include_trend: bool = True
):
    """
    Enhanced forecast endpoint with improved confidence intervals
    """
    try:
        if parsed_dataset_cache is None:
            raise HTTPException(status_code=400, detail="No data loaded")
        
        df = parsed_dataset_cache.copy()
        
        # Convert to the expected format
        #if 'order_date' in df.columns and 'revenue' in df.columns:
        #    df['date'] = df['order_date'].dt.strftime('%Y-%m-%d')
        #    df['total_demand'] = df['revenue']
        #else:
        #    raise HTTPException(status_code=400, detail="Dataset must contain 'order_date' and 'revenue' columns")
        
        # Prepare historical data for better forecasting
        daily_data = df.groupby('order_date')['revenue'].sum().reset_index()
        daily_data = daily_data.sort_values('order_date')
        
        # Calculate historical patterns
        historical_values = daily_data['revenue'].values
        
        # Base forecast calculation
        if len(historical_values) >= 14:
            base_trend = np.mean(historical_values[-14:])
            trend_slope = np.polyfit(range(len(historical_values[-30:])), historical_values[-30:], 1)[0] if len(historical_values) >= 30 else 0
        else:
            base_trend = np.mean(historical_values) if len(historical_values) > 0 else 2500
            trend_slope = 0
        
        # Generate forecast
        forecast_values = []
        for i in range(days):
            # Base value
            base_value = base_trend
            
            # Trend component
            if include_trend:
                trend_component = trend_slope * i
            else:
                trend_component = 0
            
            # Seasonal component
            if include_seasonality:
                weekly_seasonal = np.sin(i * 2 * np.pi / 7) * (base_trend * 0.1)
                monthly_seasonal = np.sin(i * 2 * np.pi / 30) * (base_trend * 0.05)
                seasonal_component = weekly_seasonal + monthly_seasonal
            else:
                seasonal_component = 0
            
            # Random component
            random_component = np.random.normal(0, base_trend * 0.03)
            
            # Combine components
            forecast_value = base_value + trend_component + seasonal_component + random_component
            forecast_values.append(max(forecast_value, base_trend * 0.2))  # Minimum threshold
        
        forecast_values = np.array(forecast_values)
        
        # Calculate enhanced confidence intervals
        if len(historical_values) >= 7:
            # Calculate residuals from trend
            trend_line = np.polyfit(range(len(historical_values)), historical_values, 1)
            trend_values = np.polyval(trend_line, range(len(historical_values)))
            residuals = historical_values - trend_values
            
            upper_bound, lower_bound = calculate_confidence_intervals(
                forecast_values, residuals, confidence_level
            )
        else:
            margin = forecast_values * 0.2
            upper_bound = forecast_values + margin
            lower_bound = forecast_values - margin
        
        # Generate date labels
        if start_date:
            start_dt = pd.to_datetime(start_date)
        else:
            start_dt = daily_data['order_date'].max() + timedelta(days=1)
        
        date_labels = [(start_dt + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(days)]
        
        return {
            "labels": date_labels,
            "values": forecast_values.tolist(),
            "confidence_upper": upper_bound.tolist(),
            "confidence_lower": lower_bound.tolist(),
            "confidence_level": confidence_level,
            "include_seasonality": include_seasonality,
            "include_trend": include_trend,
            "base_trend": float(base_trend),
            "trend_slope": float(trend_slope),
            "historical_data_points": len(historical_values)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating enhanced forecast: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)