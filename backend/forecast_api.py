# forecast_api.py

from fastapi import FastAPI, HTTPException, Request, Path as FPath, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import logging
import pandas as pd
from pathlib import Path as PPath

# Single FastAPI app with CORS
app = FastAPI(title="Supply Chain Forecast API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ======================================================================
# PREDEFINED DIMENSION VALUES (CENTRALIZED)
# ======================================================================

BRANDS = ['Huggies', 'Kleenex', 'Scott', 'Kotex', 'Depend', 'Poise', 'Other']

LOCATIONS = [
    "USA-Northeast", "USA-Southeast", "USA-Midwest", "USA-West",
    "China-Tier1", "China-Tier2",
    "Korea-Seoul", "Korea-Other",
    "Brazil-Urban", "Mexico-Urban"
]

CUSTOMERS = ["Walmart", "Target", "CVS", "Amazon", "Kroger"]
CHANNELS = ["E-Commerce", "Mass Retail", "Dollar Store", "Drug Store", "Club Store"]
PROMO_TYPES = ["Discount", "BOGO", "Coupon", "Free Shipping", "Bundle"]

# (leave BRAND_PATTERNS, validation functions, models, endpoints, etc. below unchanged)

# Brand pattern mapping for extraction
BRAND_PATTERNS = {
    'Huggies': ['HUG', 'HUGG', 'HUGGIE'],
    'Kleenex': ['KLX', 'KLE', 'KLEEN'],
    'Scott': ['SCT', 'SCOT'],
    'Kotex': ['KTX', 'KOT'],
    'Depend': ['DEP', 'DEPEND'],
    'Poise': ['POI', 'POISE'],
    'Other': ['OTH', 'OTHER']
}

# ============================================================================
# SKU IDS (numeric and product-code)
# =========================================================================

GRANULARITIES = ["Daily", "Weekly", "Monthly"]

SKU_IDS = [
    # numeric SKUs
    "25891101","25891102","25891103",
    "25891201","25891202","25891203",
    "25891301","25891302","25891303",
    "25891401","25891402","25891403",
    "25891501","25891502","25891503",
    "25891601","25891602","25891603",
    # product-code SKUs
    "DEP4021","DEP6443","DEP8703","DEP8716","DEP8815",
    "HUG1057","HUG2417","HUG4106","HUG4131","HUG4546",
    "HUG4944","HUG5391","HUG5760","HUG7268","HUG7437",
    "KLE0046","KLE0161","KLE2297","KLE7375","KLE8770",
    "KOT4935","KOT5314","KOT7682","KOT7790","KOT7996",
    "POI0777","POI1415","POI4903","POI5213",
    "SCO1989","SCO3371","SCO5286","SCO5528","SCO6732",
]

# ============================================================================
# VALIDATION FUNCTIONS
# ============================================================================

def validate_brand(brand: str) -> bool:
    """Validate if brand exists in predefined list"""
    return brand in BRANDS

def validate_location(location: str) -> bool:
    """Validate if location exists in predefined list"""
    return location in LOCATIONS

def validate_customer(customer: str) -> bool:
    """Validate if customer exists in predefined list"""
    return customer in CUSTOMERS

def validate_channel(channel: str) -> bool:
    """Validate if channel exists in predefined list"""
    return channel in CHANNELS

def extract_brand(product_code: str) -> str:
    """
    Extract brand from product code using predefined patterns
    Returns 'Other' if no match found
    """
    if not product_code:
        return 'Other'
    
    product_code_upper = product_code.upper()
    
    for brand, patterns in BRAND_PATTERNS.items():
        for pattern in patterns:
            if pattern in product_code_upper:
                return brand
    
    return 'Other'

def get_valid_dimension_values() -> Dict[str, List[str]]:
    """
    Returns all valid dimension values for API responses
    """
    return {
        "brands": BRANDS,
        "locations": LOCATIONS,
        "customers": CUSTOMERS,
        "channels": CHANNELS
    }

# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class ForecastRequest(BaseModel):
    brand: str
    location: str
    customer: str
    channel: str
    start_date: str
    end_date: str

class PromotionalAnalysisRequest(BaseModel):
    brand: Optional[str] = None
    location: Optional[str] = None
    customer: Optional[str] = None
    channel: Optional[str] = None
    start_date: str
    end_date: str

class AggregationRequest(BaseModel):
    aggregation_levels: List[str]  # e.g., ["brand", "location"]
    filters: Optional[Dict[str, Any]] = None
    start_date: str
    end_date: str

# ============================================================================
# FASTAPI APP INITIALIZATION
# ============================================================================
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.get("/")
def read_root():
    return {
        "message": "Supply Chain Forecast API",
        "version": "2.0",
        "endpoints": [
            "/dimensions",
            "/forecast",
            "/promotional-analysis",
            "/multi-level-aggregation"
        ]
    }

@app.get("/dimensions")
def get_dimensions():
    """
    Returns all valid dimension values for frontend dropdowns
    """
    return {
        "status": "success",
        "data": get_valid_dimension_values()
    }

from fastapi import FastAPI, HTTPException, Path, Query
# ... already present imports ...

# existing: app = FastAPI(...), CORS, BRANDS, LOCATIONS, etc.

VALID_DIMENSIONS = [
    "brand",
    "location",
    "customer",
    "channel",
    "sku",
    "promo_type",
    "region",
    "forecast_granularity",
]

_DATASET_DIM_VALUES: Dict[str, List[str]] = None
_FORECAST_DF: pd.DataFrame = None

# Helpers reused across endpoints
def _load_dataset_dimensions():
    global _DATASET_DIM_VALUES
    if _DATASET_DIM_VALUES is not None:
        return _DATASET_DIM_VALUES

    dataset_path = PPath(__file__).resolve().parent / "data" / "processed" / "dataset.csv"
    dim_map = {}

    try:
        if not dataset_path.exists():
            raise FileNotFoundError(f"dataset not found at {dataset_path}")

        if not dataset_path.exists():
            raise FileNotFoundError(f"dataset not found at {dataset_path}")

        df = pd.read_csv(dataset_path, dtype=str, low_memory=False)

        def uniq(col):
            if col in df.columns:
                vals = (
                    df[col]
                    .dropna()
                    .astype(str)
                    .str.strip()
                    .loc[lambda s: s != ""]
                    .unique()
                    .tolist()
                )
                vals.sort()
                return vals
            return []

        dim_map["sku"] = uniq("product_id") or SKU_IDS
        dim_map["location"] = uniq("location") or LOCATIONS
        dim_map["promo_type"] = uniq("promo_type") or PROMO_TYPES
        dim_map["customer"] = uniq("customer_id") or CUSTOMERS
        dim_map["brand"] = uniq("category") or BRANDS
        dim_map["channel"] = CHANNELS
        dim_map["region"] = []
        dim_map["forecast_granularity"] = GRANULARITIES

    except Exception as exc:
        logger.warning(f"Failed to load dataset dimensions: {exc}")
        dim_map = {
            "sku": SKU_IDS,
            "location": LOCATIONS,
            "promo_type": PROMO_TYPES,
            "customer": CUSTOMERS,
            "brand": BRANDS,
            "channel": CHANNELS,
            "region": [],
            "forecast_granularity": GRANULARITIES,
        }

    _DATASET_DIM_VALUES = dim_map
    return dim_map


def _load_forecast_df() -> pd.DataFrame:
    global _FORECAST_DF
    if _FORECAST_DF is not None:
        return _FORECAST_DF
    base_dir = Path(__file__).parent
    dataset_path = base_dir / "data" / "processed" / "dataset.csv"
    try:
        df = pd.read_csv(dataset_path)
        if "forecast_date" in df.columns:
            df["forecast_date_parsed"] = pd.to_datetime(df["forecast_date"], errors="coerce")
        else:
            df["forecast_date_parsed"] = pd.NaT
        if "base_demand_qty" not in df.columns:
            df["base_demand_qty"] = 0
        if "promotional_demand_qty" not in df.columns:
            df["promotional_demand_qty"] = 0
        _FORECAST_DF = df
    except Exception as exc:
        logger.warning(f"Failed to load forecast dataset: {exc}")
        _FORECAST_DF = pd.DataFrame()
    return _FORECAST_DF


def _build_promotional_forecast(body: dict) -> Dict[str, any]:
    """
    Build promotional vs base forecast by date from dataset.
    Falls back to synthetic if dataset missing/filtered empty.
    """
    df = _load_forecast_df()
    sku = body.get("sku_id") or body.get("skuid")
    channel = body.get("channel")
    location = body.get("location")
    region = body.get("region") or "USA"
    forecast_days = int(body.get("forecast_days") or 30)
    promo_type_filter = body.get("promo_type_filter")

    if df.empty:
        raise RuntimeError("Empty forecast dataset")

    work_df = df.copy()
    if "channel" not in work_df.columns:
        work_df["channel"] = channel if channel else None

    if sku and "product_id" in work_df.columns:
        work_df = work_df[work_df["product_id"] == str(sku)]
    if channel and "channel" in work_df.columns:
        work_df = work_df[(work_df["channel"].fillna("").str.lower()) == str(channel).lower()]
    if location and "location" in work_df.columns:
        work_df = work_df[work_df["location"] == str(location)]
    if promo_type_filter and "promo_type" in work_df.columns:
        work_df = work_df[(work_df["promo_type"].fillna("").str.lower()) == str(promo_type_filter).lower()]

    work_df = work_df.sort_values("forecast_date_parsed")
    if forecast_days > 0:
        work_df = work_df.head(forecast_days)

    if work_df.empty:
        raise RuntimeError("No promo rows after filtering")

    grouped = work_df.groupby("forecast_date_parsed").agg({
        "base_demand_qty": "sum",
        "promotional_demand_qty": "sum"
    }).reset_index()

    grouped = grouped.sort_values("forecast_date_parsed")
    dates = grouped["forecast_date_parsed"].dt.strftime("%Y-%m-%d").fillna("").tolist()
    base = grouped["base_demand_qty"].fillna(0).astype(float).tolist()
    promo = grouped["promotional_demand_qty"].fillna(0).astype(float).tolist()

    total_base = sum(base)
    total_promo = sum(promo)
    total_days = len(dates)
    promo_days = sum(1 for v in promo if v > 0)
    promo_freq = promo_days / total_days if total_days else 0
    avg_lift = (total_base + total_promo) / total_base if total_base else 0

    return {
        "dates": dates,
        "base_demand_forecast": base,
        "promotional_demand_forecast": promo,
        "forecast_days": forecast_days,
        "historical_summary": {
            "total_base_demand": total_base,
            "total_promotional_demand": total_promo,
            "promotional_vs_base_ratio": avg_lift if total_base else 0
        },
        "promotional_impact_analysis": {
            "total_promotional_days": promo_days,
            "avg_promotional_lift": avg_lift,
            "promotional_frequency": promo_freq
        },
        "regional_config": {
            "region": region,
            "forecast_granularity": body.get("forecast_granularity", "daily"),
            "promo_modeling_approach": body.get("promo_modeling_approach", "separated")
        }
    }


def _build_grouped_forecasts(body: dict) -> Dict[str, any]:
    """
    Build grouped forecasts based on aggregation_levels using the dataset.
    Falls back to synthetic if data is unavailable.
    """
    df = _load_forecast_df()
    agg_levels = body.get("aggregation_levels") or ["sku"]
    granularity = agg_levels[0] if agg_levels else "sku"
    skuid = body.get("skuid") or body.get("sku_id")
    channel = body.get("channel")
    location = body.get("location")
    start = body.get("startdate") or body.get("start_date")
    end = body.get("enddate") or body.get("end_date")
    forecast_days = int(body.get("forecastdays") or 0)

    if df.empty:
        raise RuntimeError("Empty forecast dataset")

    work_df = df.copy()

    if "channel" not in work_df.columns:
        work_df["channel"] = channel if channel else None

    if skuid and "product_id" in work_df.columns:
        work_df = work_df[work_df["product_id"] == str(skuid)]
    if channel and "channel" in work_df.columns:
        work_df = work_df[(work_df["channel"].fillna("").str.lower()) == str(channel).lower()]
    if location and "location" in work_df.columns:
        work_df = work_df[work_df["location"] == str(location)]

    if start:
        try:
            start_dt = pd.to_datetime(start)
            work_df = work_df[work_df["forecast_date_parsed"] >= start_dt]
        except Exception:
            pass
    if end:
        try:
            end_dt = pd.to_datetime(end)
            work_df = work_df[work_df["forecast_date_parsed"] <= end_dt]
        except Exception:
            pass

    if work_df.empty:
        raise RuntimeError("No rows after filtering")

    group_map = {
        "sku": ["product_id"],
        "sku_channel": ["product_id", "channel"],
        "sku_channel_location": ["product_id", "channel", "location"],
    }
    group_cols = group_map.get(granularity, ["product_id"])

    for col in group_cols:
        if col not in work_df.columns:
            work_df[col] = None

    work_df = work_df.sort_values("forecast_date_parsed")

    if forecast_days > 0:
        work_df = work_df.groupby(group_cols).apply(
            lambda g: g.head(forecast_days)
        ).reset_index(drop=True)

    agg_frames = []
    for keys, g in work_df.groupby(group_cols):
        if len(group_cols) == 1:
            key_dict = {group_cols[0]: keys}
        else:
            key_dict = {col: key for col, key in zip(group_cols, keys)}

        g = g.sort_values("forecast_date_parsed")
        dates = g["forecast_date_parsed"].dt.strftime("%Y-%m-%d").fillna("").tolist()
        base_vals = g["base_demand_qty"].fillna(0).tolist()
        promo_vals = g["promotional_demand_qty"].fillna(0).tolist()
        total_vals = [b + p for b, p in zip(base_vals, promo_vals)]

        agg_frames.append({
            "sku_id": key_dict.get("product_id"),
            "channel": key_dict.get("channel"),
            "location": key_dict.get("location"),
            "dates": dates,
            "base_forecast": base_vals,
            "promotional_forecast": promo_vals,
            "total_forecast": total_vals,
            "historical_base_avg": None,
            "historical_promo_avg": None,
            "trend_slope": 0.0,
            "has_historical_data": True,
            "forecasting_method": "aggregated",
            "data_source": "dataset"
        })

    if not agg_frames:
        raise RuntimeError("No aggregated frames")

    return {
        "granularity_level": granularity,
        "forecasts": agg_frames
    }
_DATASET_DIM_VALUES = None

def _load_dataset_dimensions():
    """
    Load distinct dimension values from processed dataset.
    Falls back to static lists if file missing or columns absent.
    """
    global _DATASET_DIM_VALUES
    if _DATASET_DIM_VALUES is not None:
        return _DATASET_DIM_VALUES

    base_dir = Path(__file__).parent
    dataset_path = base_dir / "data" / "processed" / "dataset.csv"
    dim_map = {}

    try:
        df = pd.read_csv(dataset_path)

        def uniq(col):
            if col in df.columns:
                vals = (
                    df[col]
                    .dropna()
                    .astype(str)
                    .str.strip()
                    .loc[lambda s: s != ""]
                    .unique()
                    .tolist()
                )
                vals.sort()
                return vals
            return []

        dim_map["sku"] = uniq("product_id") or SKU_IDS
        dim_map["location"] = uniq("location") or LOCATIONS
        dim_map["promo_type"] = uniq("promo_type") or PROMO_TYPES
        dim_map["customer"] = uniq("customer_id") or CUSTOMERS
        dim_map["brand"] = uniq("category") or BRANDS

        # channel not explicit in dataset (one-hot); keep static fallback
        dim_map["channel"] = CHANNELS
        # region not explicit; empty
        dim_map["region"] = []
        # forecast granularity stays static
        dim_map["forecast_granularity"] = GRANULARITIES

    except Exception as exc:
        logger.warning(f"Failed to load dataset dimensions: {exc}")
        dim_map = {
            "sku": SKU_IDS,
            "location": LOCATIONS,
            "promo_type": PROMO_TYPES,
            "customer": CUSTOMERS,
            "brand": BRANDS,
            "channel": CHANNELS,
            "region": [],
            "forecast_granularity": GRANULARITIES,
        }

    _DATASET_DIM_VALUES = dim_map
    return dim_map

@app.get("/api/dimension-values/{dimension}")
def get_dimension_values(
    dimension: str = FPath(..., description="Dimension name"),
    limit: int = Query(100, ge=1, le=1000)
):
    """
    Legacy-style endpoint used by the React UI:
    /api/dimension-values/{dimension}?limit=500

    For now:
    - brand, location, customer, channel → use centralized config
    - others (sku, promo_type, region, forecast_granularity) → dataset-driven or static fallback
    """
    try:
        dimension = dimension.lower()

        if dimension not in VALID_DIMENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported dimension '{dimension}'. "
                       f"Supported: {VALID_DIMENSIONS}"
            )

        dim_values = _load_dataset_dimensions()
        values = dim_values.get(dimension, [])

        # Apply limit
        values = values[:limit]

        return {
            "dimension": dimension,
            "values": values,
            "count": len(values)
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error loading dimension values: %s", exc)
        fallback = {
            "sku": SKU_IDS,
            "location": LOCATIONS,
            "promo_type": PROMO_TYPES,
            "customer": CUSTOMERS,
            "brand": BRANDS,
            "channel": CHANNELS,
            "region": [],
            "forecast_granularity": GRANULARITIES,
        }
        values = fallback.get(dimension, [])[:limit]
        return {
            "dimension": dimension,
            "values": values,
            "count": len(values),
            "warning": "Returned fallback values due to backend error",
            "error": str(exc)
        }


@app.post("/forecast")
def generate_forecast(request: ForecastRequest):
    """
    Generate forecast with dimension validation
    """
    try:
        # Validate all dimensions
        if not validate_brand(request.brand):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid brand '{request.brand}'. Valid brands: {BRANDS}"
            )
        
        if not validate_location(request.location):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid location '{request.location}'. Valid locations: {LOCATIONS}"
            )
        
        if not validate_customer(request.customer):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid customer '{request.customer}'. Valid customers: {CUSTOMERS}"
            )
        
        if not validate_channel(request.channel):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid channel '{request.channel}'. Valid channels: {CHANNELS}"
            )
        
        # Parse dates
        start_date = datetime.strptime(request.start_date, "%Y-%m-%d")
        end_date = datetime.strptime(request.end_date, "%Y-%m-%d")
        
        # Generate daily forecast
        forecast_data = generate_daily_forecast(
            brand=request.brand,
            location=request.location,
            customer=request.customer,
            channel=request.channel,
            start_date=start_date,
            end_date=end_date
        )
        
        return {
            "status": "success",
            "data": forecast_data,
            "metadata": {
                "brand": request.brand,
                "location": request.location,
                "customer": request.customer,
                "channel": request.channel,
                "date_range": f"{request.start_date} to {request.end_date}"
            }
        }
    
    except HTTPException:
        # Re-raise validation errors as-is
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Forecast generation error: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/promotional-analysis")
def promotional_analysis(request: PromotionalAnalysisRequest):
    """
    Analyze promotional impact with optional filters
    Uses predefined dimension values
    """
    try:
        # Validate provided dimensions
        if request.brand and not validate_brand(request.brand):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid brand. Valid brands: {BRANDS}"
            )
        
        if request.location and not validate_location(request.location):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid location. Valid locations: {LOCATIONS}"
            )
        
        if request.customer and not validate_customer(request.customer):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid customer. Valid customers: {CUSTOMERS}"
            )
        
        if request.channel and not validate_channel(request.channel):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid channel. Valid channels: {CHANNELS}"
            )
        
        # Get promotional data
        analysis_data = analyze_promotional_impact(
            brand=request.brand,
            location=request.location,
            customer=request.customer,
            channel=request.channel,
            start_date=request.start_date,
            end_date=request.end_date
        )
        
        return {
            "status": "success",
            "data": analysis_data,
            "filters_applied": {
                "brand": request.brand or "All",
                "location": request.location or "All",
                "customer": request.customer or "All",
                "channel": request.channel or "All"
            }
        }
    
    except HTTPException:
        # Re-raise validation errors as-is
        raise
    except Exception as e:
        logger.error(f"Promotional analysis error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/multi-level-aggregation")
def multi_level_aggregation(request: AggregationRequest):
    """
    Perform multi-level aggregation across dimensions
    Uses predefined dimension values
    """
    try:
        # Validate aggregation levels
        valid_levels = ["brand", "location", "customer", "channel", "sku"]
        invalid_levels = [lvl for lvl in request.aggregation_levels if lvl not in valid_levels]
        
        if invalid_levels:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid aggregation levels: {invalid_levels}. Valid: {valid_levels}"
            )
        
        # Validate filters if provided
        if request.filters:
            if "brand" in request.filters:
                brands = request.filters["brand"] if isinstance(request.filters["brand"], list) else [request.filters["brand"]]
                invalid_brands = [b for b in brands if b not in BRANDS]
                if invalid_brands:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid brands in filter: {invalid_brands}"
                    )
            
            if "location" in request.filters:
                locations = request.filters["location"] if isinstance(request.filters["location"], list) else [request.filters["location"]]
                invalid_locations = [l for l in locations if l not in LOCATIONS]
                if invalid_locations:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid locations in filter: {invalid_locations}"
                    )
            
            if "customer" in request.filters:
                customers = request.filters["customer"] if isinstance(request.filters["customer"], list) else [request.filters["customer"]]
                invalid_customers = [c for c in customers if c not in CUSTOMERS]
                if invalid_customers:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid customers in filter: {invalid_customers}"
                    )
            
            if "channel" in request.filters:
                channels = request.filters["channel"] if isinstance(request.filters["channel"], list) else [request.filters["channel"]]
                invalid_channels = [ch for ch in channels if ch not in CHANNELS]
                if invalid_channels:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid channels in filter: {invalid_channels}"
                    )
        
        # Perform aggregation
        aggregated_data = perform_multi_level_aggregation(
            aggregation_levels=request.aggregation_levels,
            filters=request.filters,
            start_date=request.start_date,
            end_date=request.end_date
        )
        
        return {
            "status": "success",
            "data": aggregated_data,
            "aggregation_levels": request.aggregation_levels,
            "filters_applied": request.filters or {}
        }
    
    except HTTPException:
        # Re-raise validation errors as-is
        raise
    except Exception as e:
        logger.error(f"Multi-level aggregation error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# CORE LOGIC FUNCTIONS
# ============================================================================

def generate_daily_forecast(
    brand: str,
    location: str,
    customer: str,
    channel: str,
    start_date: datetime,
    end_date: datetime
) -> List[Dict[str, Any]]:
    """
    Generate daily forecast data
    Uses validated dimension values
    """
    forecast_data = []
    current_date = start_date
    
    # Base demand (simplified - replace with your actual ML model)
    base_demand = get_base_demand(brand, location, customer, channel)
    
    while current_date <= end_date:
        daily_forecast = {
            "date": current_date.strftime("%Y-%m-%d"),
            "brand": brand,
            "location": location,
            "customer": customer,
            "channel": channel,
            "forecasted_demand": base_demand * (1 + (hash(str(current_date)) % 20 - 10) / 100),
            "confidence_interval": {
                "lower": base_demand * 0.85,
                "upper": base_demand * 1.15
            }
        }
        forecast_data.append(daily_forecast)
        current_date += timedelta(days=1)
    
    return forecast_data

def get_base_demand(brand: str, location: str, customer: str, channel: str) -> float:
    """
    Calculate base demand using predefined dimension values
    Replace with your actual ML model logic
    """
    # Brand-based demand multiplier
    brand_multipliers = {
        'Huggies': 1000,
        'Kleenex': 800,
        'Scott': 750,
        'Kotex': 600,
        'Depend': 500,
        'Poise': 450,
        'Other': 300
    }
    
    # Location-based multiplier
    location_multipliers = {
        "USA-Northeast": 1.2,
        "USA-Southeast": 1.1,
        "USA-Midwest": 1.0,
        "USA-West": 1.15,
        "China-Tier1": 1.3,
        "China-Tier2": 0.9,
        "Korea-Seoul": 1.1,
        "Korea-Other": 0.85,
        "Brazil-Urban": 0.95,
        "Mexico-Urban": 0.9
    }
    
    # Customer-based multiplier
    customer_multipliers = {
        "Walmart": 1.3,
        "Target": 1.1,
        "CVS": 0.9,
        "Amazon": 1.4,
        "Kroger": 1.0
    }
    
    # Channel-based multiplier
    channel_multipliers = {
        "E-Commerce": 1.25,
        "Mass Retail": 1.15,
        "Dollar Store": 0.8,
        "Drug Store": 0.95,
        "Club Store": 1.1
    }
    
    base = brand_multipliers.get(brand, 300)
    base *= location_multipliers.get(location, 1.0)
    base *= customer_multipliers.get(customer, 1.0)
    base *= channel_multipliers.get(channel, 1.0)
    
    return round(base, 2)

def analyze_promotional_impact(
    brand: Optional[str],
    location: Optional[str],
    customer: Optional[str],
    channel: Optional[str],
    start_date: str,
    end_date: str
) -> Dict[str, Any]:
    """
    Analyze promotional impact across dimensions
    Uses predefined dimension values for filtering
    """
    # Determine scope of analysis
    brands_to_analyze = [brand] if brand else BRANDS
    locations_to_analyze = [location] if location else LOCATIONS
    customers_to_analyze = [customer] if customer else CUSTOMERS
    channels_to_analyze = [channel] if channel else CHANNELS
    
    analysis_results = {
        "summary": {
            "total_promotions": 0,
            "avg_lift": 0.0,
            "total_incremental_sales": 0.0
        },
        "by_brand": {},
        "by_location": {},
        "by_customer": {},
        "by_channel": {}
    }
    
    # Analyze by brand
    for b in brands_to_analyze:
        analysis_results["by_brand"][b] = {
            "promotions_count": hash(b) % 10 + 5,
            "avg_lift_percentage": (hash(b) % 30 + 10) / 100,
            "incremental_sales": (hash(b) % 50000 + 10000)
        }
    
    # Analyze by location
    for loc in locations_to_analyze:
        analysis_results["by_location"][loc] = {
            "promotions_count": hash(loc) % 8 + 3,
            "avg_lift_percentage": (hash(loc) % 25 + 15) / 100,
            "incremental_sales": (hash(loc) % 40000 + 8000)
        }
    
    # Analyze by customer
    for cust in customers_to_analyze:
        analysis_results["by_customer"][cust] = {
            "promotions_count": hash(cust) % 12 + 4,
            "avg_lift_percentage": (hash(cust) % 28 + 12) / 100,
            "incremental_sales": (hash(cust) % 60000 + 15000)
        }
    
    # Analyze by channel
    for ch in channels_to_analyze:
        analysis_results["by_channel"][ch] = {
            "promotions_count": hash(ch) % 15 + 5,
            "avg_lift_percentage": (hash(ch) % 35 + 10) / 100,
            "incremental_sales": (hash(ch) % 45000 + 12000)
        }
    
    # Calculate summary
    analysis_results["summary"]["total_promotions"] = sum(
        v["promotions_count"] for v in analysis_results["by_brand"].values()
    )
    
    return analysis_results

def perform_multi_level_aggregation(
    aggregation_levels: List[str],
    filters: Optional[Dict[str, Any]],
    start_date: str,
    end_date: str
) -> Dict[str, Any]:
    """
    Perform multi-level aggregation
    Uses predefined dimension values
    """
    # Apply filters or use all values
    filter_brands = filters.get("brand", BRANDS) if filters else BRANDS
    filter_locations = filters.get("location", LOCATIONS) if filters else LOCATIONS
    filter_customers = filters.get("customer", CUSTOMERS) if filters else CUSTOMERS
    filter_channels = filters.get("channel", CHANNELS) if filters else CHANNELS
    
    # Ensure filters are lists
    if not isinstance(filter_brands, list):
        filter_brands = [filter_brands]
    if not isinstance(filter_locations, list):
        filter_locations = [filter_locations]
    if not isinstance(filter_customers, list):
        filter_customers = [filter_customers]
    if not isinstance(filter_channels, list):
        filter_channels = [filter_channels]
    
    aggregated_results = []
    
    # Generate aggregations based on requested levels
    if set(aggregation_levels) == {"brand"}:
        for brand in filter_brands:
            aggregated_results.append({
                "brand": brand,
                "total_demand": hash(brand) % 100000 + 50000,
                "avg_demand": hash(brand) % 1000 + 500
            })
    
    elif set(aggregation_levels) == {"brand", "location"}:
        for brand in filter_brands:
            for location in filter_locations:
                aggregated_results.append({
                    "brand": brand,
                    "location": location,
                    "total_demand": hash(f"{brand}{location}") % 50000 + 10000,
                    "avg_demand": hash(f"{brand}{location}") % 500 + 200
                })
    
    elif set(aggregation_levels) == {"brand", "customer"}:
        for brand in filter_brands:
            for customer in filter_customers:
                aggregated_results.append({
                    "brand": brand,
                    "customer": customer,
                    "total_demand": hash(f"{brand}{customer}") % 60000 + 15000,
                    "avg_demand": hash(f"{brand}{customer}") % 600 + 300
                })
    
    elif set(aggregation_levels) == {"brand", "channel"}:
        for brand in filter_brands:
            for channel in filter_channels:
                aggregated_results.append({
                    "brand": brand,
                    "channel": channel,
                    "total_demand": hash(f"{brand}{channel}") % 55000 + 12000,
                    "avg_demand": hash(f"{brand}{channel}") % 550 + 250
                })
    
    elif set(aggregation_levels) == {"location", "customer"}:
        for location in filter_locations:
            for customer in filter_customers:
                aggregated_results.append({
                    "location": location,
                    "customer": customer,
                    "total_demand": hash(f"{location}{customer}") % 70000 + 20000,
                    "avg_demand": hash(f"{location}{customer}") % 700 + 400
                })
    
    elif set(aggregation_levels) == {"sku"}:
        for sku in SKU_IDS:
            aggregated_results.append({
                "sku": sku,
                "total_demand": hash(sku) % 10000 + 5000,
                "avg_demand": hash(sku) % 200 + 25
            })
    elif set(aggregation_levels) == {"sku", "channel"}:
        for sku in SKU_IDS:
            for channel in filter_channels:
                aggregated_results.append({
                    "sku": sku,
                    "channel": channel,
                    "total_demand": hash(f"{sku}{channel}") % 8000 + 3000,
                    "avg_demand": hash(f"{sku}{channel}") % 100 + 20
                })
    elif set(aggregation_levels) == {"sku", "channel", "location"}:
        for sku in SKU_IDS:
            for channel in filter_channels:
                for location in filter_locations:
                    aggregated_results.append({
                        "sku": sku,
                        "channel": channel,
                        "location": location,
                        "total_demand": hash(f"{sku}{channel}{location}") % 6000 + 1500,
                        "avg_demand": hash(f"{sku}{channel}{location}") % 70 + 10
                    })
    else:
        # Default: aggregate across all combinations
        for brand in filter_brands:
            for location in filter_locations:
                for customer in filter_customers:
                    for channel in filter_channels:
                        aggregated_results.append({
                            "brand": brand,
                            "location": location,
                            "customer": customer,
                            "channel": channel,
                            "total_demand": hash(f"{brand}{location}{customer}{channel}") % 30000 + 5000,
                            "avg_demand": hash(f"{brand}{location}{customer}{channel}") % 300 + 100
                        })
    
    return {
        "aggregated_data": aggregated_results,
        "record_count": len(aggregated_results)
    }

from fastapi import Request

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/api/daily-forecast")
async def daily_forecast_api(request: Request):
    """
    Daily forecast endpoint shaped for the React UI.
    Expects JSON with:
      - skuid (str)
      - channel (str, optional)
      - location (str, optional)
      - startdate (YYYY-MM-DD)
      - enddate (YYYY-MM-DD)
      - forecastdays (int)
      - aggregation_levels (list[str]) e.g. ["sku_channel_location"]
    Returns a forecasts array with dates and synthetic values.
    """
    body = await request.json()

    try:
        # Try real aggregation from dataset
        return _build_grouped_forecasts(body)
    except Exception as exc:
        logger.warning(f"Falling back to synthetic forecast: {exc}")
        # Fallback synthetic path
        try:
            skuid = body.get("skuid") or body.get("sku_id") or "unknown_sku"
            channel = body.get("channel")
            location = body.get("location")
            start = body.get("startdate") or body.get("start_date")
            end = body.get("enddate") or body.get("end_date")
            forecast_days = int(body.get("forecastdays") or 0)
            agg_levels = body.get("aggregation_levels") or []
            granularity = agg_levels[0] if agg_levels else "sku"
            granularity_factor = {
                "sku": 1.0,
                "sku_channel": 1.4,
                "sku_channel_location": 1.8,
            }.get(granularity, 1.0)

            dates = []
            if start and end:
                start_dt = pd.to_datetime(start)
                end_dt = pd.to_datetime(end)
                dates = pd.date_range(start_dt, end_dt, freq="D").strftime("%Y-%m-%d").tolist()
            if not dates and forecast_days > 0:
                today = pd.Timestamp.today().normalize()
                dates = pd.date_range(today, periods=forecast_days, freq="D").strftime("%Y-%m-%d").tolist()
            if not dates:
                today = pd.Timestamp.today().normalize()
                dates = pd.date_range(today, periods=30, freq="D").strftime("%Y-%m-%d").tolist()

            n = len(dates)
            base = [round((100 + i * 2) * granularity_factor, 2) for i in range(n)]
            promo = [0 for _ in range(n)]
            total = [b + p for b, p in zip(base, promo)]

            return {
                "granularity_level": granularity,
                "forecasts": [
                    {
                        "sku_id": skuid,
                        "channel": channel,
                        "location": location,
                        "dates": dates,
                        "base_forecast": base,
                        "promotional_forecast": promo,
                        "total_forecast": total,
                        "historical_base_avg": None,
                        "historical_promo_avg": None,
                        "trend_slope": 0.0,
                        "has_historical_data": False,
                        "forecasting_method": "demo",
                        "data_source": "demo"
                    }
                ]
            }
        except Exception as inner_exc:
            logger.exception("Error building synthetic forecast response: %s", inner_exc)
            raise HTTPException(status_code=500, detail=f"Failed to generate forecast: {inner_exc}")


@app.post("/api/promotional-forecast")
async def promotional_forecast_api(request: Request):
    """
    Promotional forecast endpoint shaped for the UI.
    """
    body = await request.json()
    try:
        return _build_promotional_forecast(body)
    except Exception as exc:
        logger.warning(f"Falling back to synthetic promotional forecast: {exc}")
        try:
            forecast_days = int(body.get("forecast_days") or 30)
            dates = pd.date_range(pd.Timestamp.today().normalize(), periods=forecast_days, freq="D").strftime("%Y-%m-%d").tolist()
            base = [100 + i * 2 for i in range(len(dates))]
            promo = [20 + i for i in range(len(dates))]
            total_base = sum(base)
            total_promo = sum(promo)
            promo_days = len([v for v in promo if v > 0])
            promo_freq = promo_days / len(dates) if dates else 0
            avg_lift = (total_base + total_promo) / total_base if total_base else 0

            return {
                "dates": dates,
                "base_demand_forecast": base,
                "promotional_demand_forecast": promo,
                "forecast_days": forecast_days,
                "historical_summary": {
                    "total_base_demand": total_base,
                    "total_promotional_demand": total_promo,
                    "promotional_vs_base_ratio": avg_lift if total_base else 0
                },
                "promotional_impact_analysis": {
                    "total_promotional_days": promo_days,
                    "avg_promotional_lift": avg_lift,
                    "promotional_frequency": promo_freq
                },
                "regional_config": {
                    "region": body.get("region", "USA"),
                    "forecast_granularity": body.get("forecast_granularity", "daily"),
                    "promo_modeling_approach": body.get("promo_modeling_approach", "separated")
                }
            }
        except Exception as inner_exc:
            logger.exception("Error building synthetic promotional forecast: %s", inner_exc)
            raise HTTPException(status_code=500, detail=f"Failed to generate promotional forecast: {inner_exc}")


# Scenario forecast endpoint (stub for UI)
@app.post("/api/scenario-forecast")
async def scenario_forecast_api(request: Request):
    """
    Stub endpoint to satisfy the UI's scenario forecast call.
    Returns synthetic series with confidence bounds, influenced by scenario inputs.
    """
    body = await request.json()
    days = int(body.get("forecast_days", 30) or 30)
    scenario = body.get("scenario", {}) or {}

    # Extract multipliers with safe defaults (1.0)
    order_qty = float(scenario.get("order_qty", 1.0) or 1.0)
    revenue = float(scenario.get("revenue", 1.0) or 1.0)
    temperature = float(scenario.get("temperature", 1.0) or 1.0)
    price = float(scenario.get("price", 1.0) or 1.0)
    discount = float(scenario.get("discount", 1.0) or 1.0)
    promotion = float(scenario.get("promotion", 1.0) or 1.0)
    inflation = float(scenario.get("inflation", 1.0) or 1.0)

    # Build a combined multiplier so sliders actually change the series
    base_multiplier = order_qty * revenue * temperature * price * promotion * discount * inflation
    trend = (temperature - 1.0) * 5  # temperature drives slight slope

    labels = [f"Day {i+1}" for i in range(days)]
    values = [round(100 * base_multiplier + i * (2 + trend), 2) for i in range(days)]
    confidence_upper = [round(v + 5, 2) for v in values]
    confidence_lower = [round(v - 5, 2) for v in values]

    return {
        "labels": labels,
        "values": values,
        "confidence_upper": confidence_upper,
        "confidence_lower": confidence_lower,
        "feature_count": 0,
        "features_used": [],
        "metadata": {"echo": body},
    }

@app.get("/apidaily-forecast")
def daily_forecast_get():
    return {"forecast": "Sample GET forecast data. Replace as needed."}

@app.get("/run-validation")
def run_validation_pipeline():
    try:
        from src.pipelines.data_validation_pipeline import DataValidationPipeline
        pipeline = DataValidationPipeline(config_path="configs/config.yaml")
        success = pipeline.run_pipeline()
        if success:
            return {"message": "Pipeline completed successfully!"}
        else:
            return {"message": "Pipeline finished with issues. Check logs."}
    except Exception as e:
        logger.exception(f"Unexpected error in run_validation: {e}")
        raise HTTPException(status_code=500, detail=f"Critical error occurred: {e}")


# ============================================================================
# HELPER ENDPOINTS FOR DATA EXTRACTION
# ============================================================================

@app.post("/extract-brand-from-product")
def extract_brand_from_product(product_code: str):
    """
    Extract brand from product code using predefined patterns
    """
    extracted_brand = extract_brand(product_code)
    
    return {
        "product_code": product_code,
        "extracted_brand": extracted_brand,
        "valid": validate_brand(extracted_brand)
    }

# ============================================================================
# RUN SERVER
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
