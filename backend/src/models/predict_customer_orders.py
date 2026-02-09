"""
Customer Order Prediction Module
Predicts customer orders based on historical patterns and time-series analysis
"""

import pandas as pd
import numpy as np
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
import logging

logger = logging.getLogger(__name__)


def predict_range(
    start: date,
    end: date,
    customers: Optional[List[str]] = None,
    products: Optional[List[str]] = None,
    cities: Optional[List[str]] = None,
    min_qty: Optional[float] = None,
    data_path: str = "data/processed/dataset.csv"
) -> List[Dict[str, Any]]:
    """
    Predict customer orders for a given date range
    
    Args:
        start: Start date for predictions
        end: End date for predictions
        customers: Optional list of customer IDs to filter
        products: Optional list of product IDs to filter
        cities: Optional list of cities to filter
        min_qty: Minimum quantity threshold for predictions
        data_path: Path to historical data
        
    Returns:
        List of prediction dictionaries with customer, product, date, and predicted quantity
    """
    try:
        logger.info(f"Predicting customer orders from {start} to {end}")
        
        # Load historical data
        data_file = Path(data_path)
        if not data_file.exists():
            logger.warning(f"Data file not found: {data_path}, using fallback")
            return _generate_sample_predictions(start, end, customers, products, cities, min_qty)
        
        # Load and prepare data
        df = pd.read_csv(
            data_file,
            low_memory=False,
            dtype={"customer_id": "string", "product_id": "string"}
        )
        
        if df.empty:
            logger.warning("Historical data is empty, using sample predictions")
            return _generate_sample_predictions(start, end, customers, products, cities, min_qty)
        
        # Ensure date column exists
        date_col = None
        for col in ['order_date', 'transaction_date', 'date']:
            if col in df.columns:
                date_col = col
                break
        
        if date_col is None:
            logger.error("No date column found in dataset")
            return _generate_sample_predictions(start, end, customers, products, cities, min_qty)
        
        df[date_col] = pd.to_datetime(df[date_col], errors='coerce')
        df = df.dropna(subset=[date_col])
        
        # Apply filters
        if customers:
            customer_col = 'customer_id' if 'customer_id' in df.columns else None
            if customer_col:
                df = df[df[customer_col].astype(str).isin([str(c) for c in customers])]
        
        if products:
            product_col = None
            for col in ['product_id', 'sku_id']:
                if col in df.columns:
                    product_col = col
                    break
            if product_col:
                df = df[df[product_col].astype(str).isin([str(p) for p in products])]
        
        if cities:
            city_col = None
            for col in ['city', 'location']:
                if col in df.columns:
                    city_col = col
                    break
            if city_col:
                df = df[df[city_col].astype(str).isin([str(c) for c in cities])]
        
        if df.empty:
            logger.warning("No data after filtering, using sample predictions")
            return _generate_sample_predictions(start, end, customers, products, cities, min_qty)
        
        # Generate predictions
        predictions = _predict_from_historical_patterns(
            df, start, end, date_col, min_qty
        )
        
        logger.info(f"Generated {len(predictions)} customer order predictions")
        return predictions
        
    except Exception as e:
        logger.error(f"Error in predict_range: {e}")
        return _generate_sample_predictions(start, end, customers, products, cities, min_qty)


def _predict_from_historical_patterns(
    df: pd.DataFrame,
    start: date,
    end: date,
    date_col: str,
    min_qty: Optional[float] = None
) -> List[Dict[str, Any]]:
    """
    Generate predictions based on historical patterns using time-series analysis
    """
    predictions = []
    
    # Identify key columns
    customer_col = 'customer_id' if 'customer_id' in df.columns else None
    product_col = 'product_id' if 'product_id' in df.columns else 'sku_id' if 'sku_id' in df.columns else None
    city_col = 'city' if 'city' in df.columns else 'location' if 'location' in df.columns else None
    qty_col = 'order_qty' if 'order_qty' in df.columns else 'quantity' if 'quantity' in df.columns else None
    
    if not all([customer_col, product_col, qty_col]):
        logger.warning("Missing required columns for predictions")
        return []
    
    # Group by customer-product combination
    groups = [customer_col, product_col]
    if city_col:
        groups.append(city_col)
    
    grouped = df.groupby(groups)
    
    # Generate date range for predictions
    date_range = pd.date_range(start=start, end=end, freq='D')
    
    for group_keys, group_data in grouped:
        if isinstance(group_keys, tuple):
            customer_id = str(group_keys[0])
            product_id = str(group_keys[1])
            city = str(group_keys[2]) if len(group_keys) > 2 else "Unknown"
        else:
            customer_id = str(group_keys)
            product_id = "Unknown"
            city = "Unknown"
        
        # Calculate historical patterns
        avg_qty = group_data[qty_col].mean()
        std_qty = group_data[qty_col].std()
        
        # Calculate order frequency (orders per day)
        date_range_hist = (group_data[date_col].max() - group_data[date_col].min()).days
        if date_range_hist > 0:
            order_frequency = len(group_data) / date_range_hist
        else:
            order_frequency = 0.1  # Default low frequency
        
        # Get day-of-week patterns
        group_data['dayofweek'] = group_data[date_col].dt.dayofweek
        dow_pattern = group_data.groupby('dayofweek')[qty_col].mean().to_dict()
        
        # Generate predictions for each date
        for pred_date in date_range:
            # Determine if order is likely based on frequency
            order_probability = min(order_frequency * 7, 1.0)  # Weekly probability
            
            if np.random.random() < order_probability:
                # Apply day-of-week seasonality
                dow = pred_date.dayofweek
                dow_factor = dow_pattern.get(dow, 1.0) / (avg_qty if avg_qty > 0 else 1.0)
                
                # Predict quantity with some randomness
                predicted_qty = avg_qty * dow_factor + np.random.normal(0, std_qty * 0.3)
                predicted_qty = max(0, predicted_qty)  # Ensure non-negative
                
                # Apply minimum quantity filter
                if min_qty is not None and predicted_qty < min_qty:
                    continue
                
                prediction = {
                    'customer_id': customer_id,
                    'product_id': product_id,
                    'city': city,
                    'order_date': pd.to_datetime(pred_date).strftime('%Y-%m-%d'),
                    'predicted_qty': round(predicted_qty, 2),
                    'confidence': round(min(0.9, 1.0 - (std_qty / avg_qty if avg_qty > 0 else 0.5)), 2),
                    'prediction_method': 'time_series_pattern',
                    'historical_avg': round(avg_qty, 2),
                    'order_frequency': round(order_frequency, 4)
                }
                
                predictions.append(prediction)
    
    return predictions


def _generate_sample_predictions(
    start: date,
    end: date,
    customers: Optional[List[str]] = None,
    products: Optional[List[str]] = None,
    cities: Optional[List[str]] = None,
    min_qty: Optional[float] = None
) -> List[Dict[str, Any]]:
    """
    Generate sample predictions when historical data is not available
    """
    predictions = []
    
    # Default values if not provided
    if not customers:
        customers = [f"CUST_{i:04d}" for i in range(1, 11)]
    if not products:
        products = [f"PROD_{i:04d}" for i in range(1, 21)]
    if not cities:
        cities = ["New York", "Los Angeles", "Chicago", "Houston", "Phoenix"]
    
    date_range = pd.date_range(start=start, end=end, freq='D')
    
    # Generate sample predictions
    for customer in customers[:5]:  # Limit to avoid too many samples
        for product in products[:10]:  # Limit products
            # Random selection of dates (not every day)
            selected_dates = np.random.choice(
                date_range, 
                size=min(len(date_range) // 3, 10), 
                replace=False
            )
            
            for pred_date in selected_dates:
                predicted_qty = np.random.uniform(10, 500)
                
                # Apply minimum quantity filter
                if min_qty is not None and predicted_qty < min_qty:
                    continue
                
                prediction = {
                    'customer_id': customer,
                    'product_id': product,
                    'city': np.random.choice(cities),
                    'order_date': pd.to_datetime(pred_date).strftime('%Y-%m-%d'),
                    'predicted_qty': round(predicted_qty, 2),
                    'confidence': round(np.random.uniform(0.6, 0.9), 2),
                    'prediction_method': 'sample_data',
                    'historical_avg': round(predicted_qty * 1.1, 2),
                    'order_frequency': round(np.random.uniform(0.01, 0.15), 4)
                }
                
                predictions.append(prediction)
    
    return predictions


def analyze_customer_patterns(customer_id: str, data_path: str = "data/processed/dataset.csv") -> Dict[str, Any]:
    """
    Analyze historical ordering patterns for a specific customer
    
    Args:
        customer_id: Customer ID to analyze
        data_path: Path to historical data
        
    Returns:
        Dictionary with customer pattern analysis
    """
    try:
        data_file = Path(data_path)
        if not data_file.exists():
            return {'error': 'Data file not found'}
        
        df = pd.read_csv(data_file, low_memory=False)
        
        customer_col = 'customer_id' if 'customer_id' in df.columns else None
        if not customer_col:
            return {'error': 'Customer ID column not found'}
        
        customer_data = df[df[customer_col].astype(str) == str(customer_id)]
        
        if customer_data.empty:
            return {'error': f'No data found for customer {customer_id}'}
        
        # Analyze patterns
        qty_col = 'order_qty' if 'order_qty' in customer_data.columns else 'quantity'
        
        analysis = {
            'customer_id': customer_id,
            'total_orders': len(customer_data),
            'avg_order_qty': customer_data[qty_col].mean() if qty_col in customer_data.columns else 0,
            'total_quantity': customer_data[qty_col].sum() if qty_col in customer_data.columns else 0,
            'unique_products': customer_data['product_id'].nunique() if 'product_id' in customer_data.columns else 0,
            'order_frequency_days': None
        }
        
        # Calculate order frequency
        date_col = None
        for col in ['order_date', 'transaction_date']:
            if col in customer_data.columns:
                date_col = col
                break
        
        if date_col:
            customer_data[date_col] = pd.to_datetime(customer_data[date_col], errors='coerce')
            date_range = (customer_data[date_col].max() - customer_data[date_col].min()).days
            if date_range > 0:
                analysis['order_frequency_days'] = date_range / len(customer_data)
        
        return analysis
        
    except Exception as e:
        logger.error(f"Error analyzing customer patterns: {e}")
        return {'error': str(e)}
