#!/usr/bin/env python3

import sys
import logging
from pathlib import Path
from typing import Dict, List
from fastapi import FastAPI, Request, HTTPException, Path as FPath, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd

# Add root path for src import resolution
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Reuse constants from forecast_api when available
try:
    from forecast_api import (
        BRANDS,
        LOCATIONS,
        CUSTOMERS,
        CHANNELS,
        SKU_IDS,
        GRANULARITIES,
        PROMO_TYPES,
    )
except Exception:
    BRANDS = ['Huggies', 'Kleenex', 'Scott', 'Kotex', 'Depend', 'Poise', 'Other']
    LOCATIONS = []
    CUSTOMERS = []
    CHANNELS = ["E-Commerce", "Mass Retail", "Dollar Store", "Drug Store", "Club Store"]
    SKU_IDS = []
    GRANULARITIES = ["Daily", "Weekly", "Monthly"]
    PROMO_TYPES = []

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

# cache for dimension values
_DATASET_DIM_VALUES: Dict[str, List[str]] = None
_FORECAST_DF: pd.DataFrame = None

def _load_dataset_dimensions():
    """
    Load distinct dimension values from processed dataset with safe fallbacks.
    """
    global _DATASET_DIM_VALUES
    if _DATASET_DIM_VALUES is not None:
        return _DATASET_DIM_VALUES

    dataset_path = Path(__file__).resolve().parent / "data" / "processed" / "dataset.csv"
    dim_map: Dict[str, List[str]] = {}

    try:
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
        dim_map["channel"] = CHANNELS  # one-hot in dataset; keep static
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
    """
    Load the processed dataset once for forecasting/aggregation.
    """
    global _FORECAST_DF
    if _FORECAST_DF is not None:
        return _FORECAST_DF
    dataset_path = project_root / "data" / "processed" / "dataset.csv"
    try:
        df = pd.read_csv(dataset_path)
        # Parse forecast_date if present
        if "forecast_date" in df.columns:
            df["forecast_date_parsed"] = pd.to_datetime(
                df["forecast_date"], errors="coerce"
            )
        else:
            df["forecast_date_parsed"] = pd.NaT
        # Ensure helpful fallbacks
        if "base_demand_qty" not in df.columns:
            df["base_demand_qty"] = 0
        if "promotional_demand_qty" not in df.columns:
            df["promotional_demand_qty"] = 0
        _FORECAST_DF = df
    except Exception as exc:
        logger.warning(f"Failed to load forecast dataset: {exc}")
        _FORECAST_DF = pd.DataFrame()
    return _FORECAST_DF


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

    # If dataset missing, caller should handle fallback
    if df.empty:
        raise RuntimeError("Empty forecast dataset")

    work_df = df.copy()

    # Add channel column if missing (one-hot in dataset); use provided channel
    if "channel" not in work_df.columns:
        work_df["channel"] = channel if channel else None

    # Filters
    if skuid and "product_id" in work_df.columns:
        work_df = work_df[work_df["product_id"] == str(skuid)]
    if channel and "channel" in work_df.columns:
        work_df = work_df[(work_df["channel"].fillna("").str.lower()) == str(channel).lower()]
    if location and "location" in work_df.columns:
        work_df = work_df[work_df["location"] == str(location)]

    # Date filtering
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

    # If still empty, try fallback later
    if work_df.empty:
        raise RuntimeError("No rows after filtering")

    # Determine grouping columns
    group_map = {
        "sku": ["product_id"],
        "sku_channel": ["product_id", "channel"],
        "sku_channel_location": ["product_id", "channel", "location"],
    }
    group_cols = group_map.get(granularity, ["product_id"])

    # Ensure required columns exist
    for col in group_cols:
        if col not in work_df.columns:
            work_df[col] = None

    # Sort by date
    work_df = work_df.sort_values("forecast_date_parsed")

    # Limit by forecast_days if provided (take earliest N days)
    if forecast_days > 0:
        work_df = work_df.groupby(group_cols).apply(
            lambda g: g.head(forecast_days)
        ).reset_index(drop=True)

    # Aggregate: sum base/promotional per date per group
    agg_frames = []
    for keys, g in work_df.groupby(group_cols):
        # keys can be scalar or tuple
        if len(group_cols) == 1:
            key_dict = {group_cols[0]: keys}
        else:
            key_dict = {col: key for col, key in zip(group_cols, keys)}

        # build series per date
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

# Import the validation pipeline
try:
    from src.pipelines.data_validation_pipeline import DataValidationPipeline
except ImportError as e:
    print(f"❌ Import Error: {e}")
    print("📋 Check your PYTHONPATH or src structure.")
    sys.exit(1)

# Initialize FastAPI
app = FastAPI()

# ---- ADD CORS middleware here ----
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # or ["http://localhost:3000"] for stricter dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# ----------------------------------

# Set up logging
logger = logging.getLogger(__name__)

# Root endpoint
@app.get("/")
def read_root():
    return {"message": "Hello, Welcome to Supply Chain Forecasting!"}

# Healthcheck endpoint
@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.get("/api/dimension-values/{dimension}")
def get_dimension_values(
    dimension: str = FPath(..., description="Dimension name"),
    limit: int = Query(100, ge=1, le=1000)
):
    """
    Dimension values for dropdowns (dataset-driven with fallbacks).
    """
    try:
        dimension = dimension.lower()

        if dimension not in VALID_DIMENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported dimension '{dimension}'. Supported: {VALID_DIMENSIONS}"
            )

        dim_values = _load_dataset_dimensions()
        values = dim_values.get(dimension, [])[:limit]

        return {
            "dimension": dimension,
            "values": values,
            "count": len(values)
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error loading dimension values: %s", exc)
        # hard fallback to static lists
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

# Daily forecast POST endpoint for Ad-Hoc Forecast logic
@app.post("/api/daily-forecast")
async def daily_forecast_api(request: Request):
    """
    Demo daily forecast endpoint shaped for the frontend chart.
    Expects JSON with:
      - skuid (str)
      - channel (str, optional)
      - location (str, optional)
      - startdate (YYYY-MM-DD)
      - enddate (YYYY-MM-DD)
      - forecastdays (int, derived by UI)
      - aggregation_levels (list[str]) e.g. ["sku_channel_location"]
    Returns a single forecast entry with dates and simple synthetic values.
    """
    body = await request.json()

    try:
        # Try real aggregation from dataset
        return _build_grouped_forecasts(body)
    except Exception as exc:
        logger.warning(f"Falling back to synthetic forecast: {exc}")
        # Fallback synthetic path (previous behavior)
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
            return JSONResponse(
                content={"detail": f"Failed to generate forecast: {inner_exc}"},
                status_code=500,
            )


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
            return JSONResponse(
                content={"detail": f"Failed to generate promotional forecast: {inner_exc}"},
                status_code=500,
            )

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

# Original daily-forecast GET (optional, can be removed if not used)
@app.get("/apidaily-forecast")
def daily_forecast_get():
    return {"forecast": "Sample GET forecast data. Replace as needed."}

# Route to trigger data validation pipeline
@app.get("/run-validation")
def run_validation_pipeline():
    """
    Runs the data validation pipeline and returns the result.
    """
    try:
        print("🚀 Starting Unified Orders Data Validation Pipeline")
        print("=" * 60)

        # Instantiate and run the pipeline
        pipeline = DataValidationPipeline(config_path="configs/config.yaml")
        success = pipeline.run_pipeline()

        if success:
            return JSONResponse(content={"message": "🎉 Pipeline completed successfully!"}, status_code=200)
        else:
            return JSONResponse(content={"message": "❌ Pipeline finished with issues. Check logs."}, status_code=500)

    except KeyboardInterrupt:
        return JSONResponse(content={"message": "⚠️  Interrupted by user."}, status_code=400)

    except Exception as e:
        logger.exception(f"Unexpected error in main: {e}")
        return JSONResponse(content={"message": f"❌ Critical error occurred: {e}"}, status_code=500)

if __name__ == "__main__":
    # Run FastAPI with uvicorn
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
