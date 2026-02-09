# System Architecture - Supply Chain Forecasting

## Component Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND (React)                        │
│                     http://localhost:3000                       │
│  ┌───────────────┐  ┌──────────────┐  ┌────────────────────┐  │
│  │  Dashboard    │  │  Forecasting │  │  Scenario Analysis │  │
│  │  Components   │  │  Charts      │  │  Tools             │  │
│  └───────────────┘  └──────────────┘  └────────────────────┘  │
└──────────────────────────┬──────────────────────────────────────┘
                           │ HTTP/REST API
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                  BACKEND (FastAPI + Python)                     │
│                     http://localhost:8000                       │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │                    API Layer (FastAPI)                    │ │
│  │  ┌────────────┐ ┌──────────────┐ ┌──────────────────┐   │ │
│  │  │ forecast_  │ │ forecast_    │ │ main.py          │   │ │
│  │  │ api.py     │ │ helpers.py   │ │ (Entry Point)    │   │ │
│  │  └────────────┘ └──────────────┘ └──────────────────┘   │ │
│  └──────────────────────────────────────────────────────────┘ │
│                           │                                     │
│                           ▼                                     │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │                  Business Logic Layer                     │ │
│  │                        (src/)                              │ │
│  │                                                            │ │
│  │  ┌─────────────────────────────────────────────────────┐ │ │
│  │  │              Models (src/models/)                    │ │ │
│  │  │                                                       │ │ │
│  │  │  ┌──────────────────────────────────────────────┐   │ │ │
│  │  │  │   ScenarioEngine                             │   │ │ │
│  │  │  │   - What-if analysis                         │   │ │ │
│  │  │  │   - Business factor adjustments              │   │ │ │
│  │  │  │   - Multi-scenario comparison                │   │ │ │
│  │  │  └──────────────────────────────────────────────┘   │ │ │
│  │  │                                                       │ │ │
│  │  │  ┌──────────────────────────────────────────────┐   │ │ │
│  │  │  │   predict_customer_orders                    │   │ │ │
│  │  │  │   - Time-series forecasting                  │   │ │ │
│  │  │  │   - Pattern recognition                      │   │ │ │
│  │  │  │   - Customer-level predictions               │   │ │ │
│  │  │  └──────────────────────────────────────────────┘   │ │ │
│  │  └─────────────────────────────────────────────────────┘ │ │
│  │                                                            │ │
│  │  ┌─────────────────────────────────────────────────────┐ │ │
│  │  │           Pipelines (src/pipelines/)                 │ │ │
│  │  │                                                       │ │ │
│  │  │  ┌──────────────────────────────────────────────┐   │ │ │
│  │  │  │   DataValidationPipeline                     │   │ │ │
│  │  │  │   - Schema validation                        │   │ │ │
│  │  │  │   - Data quality checks                      │   │ │ │
│  │  │  │   - Business rule validation                 │   │ │ │
│  │  │  └──────────────────────────────────────────────┘   │ │ │
│  │  └─────────────────────────────────────────────────────┘ │ │
│  └──────────────────────────────────────────────────────────┘ │
│                           │                                     │
│                           ▼                                     │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │                    Data Layer                             │ │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │ │
│  │  │ DataManager  │  │ CSV Files    │  │ ML Models    │   │ │
│  │  │ (In-Memory)  │  │ (data/)      │  │ (models/)    │   │ │
│  │  └──────────────┘  └──────────────┘  └──────────────┘   │ │
│  └──────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## Data Flow

### 1. Forecast Request Flow
```
User → Frontend → API Endpoint → DataManager → Historical Data
                                      ↓
                               ScenarioEngine/Predictor
                                      ↓
                               Apply Business Logic
                                      ↓
                               Return Predictions
                                      ↓
Frontend ← JSON Response ← Format Results
```

### 2. Scenario Analysis Flow
```
User Inputs → Frontend → POST /api/scenario-forecast
                              ↓
                        Parse Parameters
                              ↓
                        Load Baseline Forecast
                              ↓
                        ScenarioEngine.apply_scenario()
                              ↓
                        Apply Multipliers & Factors
                              ↓
                        Calculate Variance
                              ↓
Frontend ← Scenario Results ← JSON Response
```

### 3. Data Validation Flow
```
Trigger → GET /run-validation → DataValidationPipeline
                                       ↓
                                 Load Config (YAML)
                                       ↓
                                 Load Dataset
                                       ↓
                          ┌───────────┴───────────┐
                          ▼                       ▼
                  Schema Check            Business Rules
                          ▼                       ▼
                  Type Check              Quality Metrics
                          └───────────┬───────────┘
                                      ▼
                              Generate Report
                                      ▼
                              Return Results
```

## Key Components

### **Frontend (React)**
- **Location:** `frontend/src/`
- **Main Files:**
  - `App.js` - Main application component
  - `components/` - UI components
  - `index.js` - Entry point

### **Backend API (FastAPI)**
- **Location:** `backend/`
- **Main Files:**
  - `forecast_api.py` - Primary API server (193 KB)
  - `forecast_helpers.py` - Helper functions (84 KB)
  - `main.py` - Alternative entry point

### **Business Logic (src/)**
- **Location:** `backend/src/`
- **Modules:**
  - `models/scenario_engine.py` - Scenario modeling
  - `models/predict_customer_orders.py` - Order prediction
  - `pipelines/data_validation_pipeline.py` - Data validation

### **Configuration**
- **Location:** `backend/configs/`
- **Files:**
  - `config.yaml` - Validation rules and thresholds
  - `.env` - Environment variables

### **Data Storage**
- **Location:** `backend/data/`
- **Structure:**
  - `processed/dataset.csv` - Main processed dataset
  - `raw/DataCoSupplyChainDataset.csv` - Raw source data
  - `forecasts/` - Saved forecast versions

### **ML Models**
- **Location:** `backend/models/`
- **Files:**
  - `supply_chain_model.pkl` - Trained ML model (optional)

## Technology Stack

### **Frontend**
- React 18.3.1
- Chart.js 4.5.0
- Recharts 3.2.1
- Framer Motion 12.23.12
- Papaparse 5.5.3 (CSV parsing)

### **Backend**
- FastAPI 0.115.12
- Uvicorn 0.34.2 (ASGI server)
- Pandas 2.2.3
- NumPy 2.2.6
- Scikit-learn 1.6.1
- XGBoost 3.0.2
- LightGBM
- PyYAML

### **Data Processing**
- Pandas for data manipulation
- NumPy for numerical operations
- Joblib for model serialization

## API Endpoints Map

```
GET /
├── Returns: Welcome message

GET /health
├── Returns: Health status

POST /api/daily-forecast
├── Input: DailyForecastParams
├── Returns: Daily forecast predictions

POST /api/scenario-forecast
├── Input: ScenarioParams
├── Returns: Scenario-adjusted forecasts

POST /api/customer-orders/predict
├── Input: CustomerOrdersPredictRequest
├── Returns: Customer order predictions

GET /run-validation
├── Returns: DataValidationPipeline results

GET /api/forecast-versions
├── Returns: List of available forecast versions

GET /api/forecast-versions/{version_id}
├── Returns: Specific forecast version data (CSV)
```

## Uniform Model Architecture

All three models follow a consistent pattern:

### **Input**
- Historical data (via DataManager)
- User parameters (dates, filters, scenarios)

### **Processing**
- Load and validate data
- Apply business logic
- Calculate predictions/adjustments

### **Output**
- Structured predictions (DataFrame or List[Dict])
- Metadata (confidence, method, timestamps)
- Error handling with graceful fallbacks

## Error Handling Strategy

### **Level 1: Data Layer**
- Missing files → Use fallbacks or sample data
- Invalid data → Log warnings, skip/impute

### **Level 2: Business Logic**
- Missing historical data → Use statistical methods
- Invalid parameters → Return error with suggestions

### **Level 3: API Layer**
- Caught exceptions → Return HTTP 500 with details
- Validation errors → Return HTTP 400 with guidance

## Performance Considerations

### **Caching**
- Prediction cache with 10-minute TTL
- In-memory storage for recent results

### **Pagination**
- Large datasets streamed as CSV
- Limit in-memory processing

### **Async Operations**
- FastAPI async endpoints
- Background tasks for long-running operations

## Security Features

### **API Key Authentication** (Optional)
- Environment variable: `FORECAST_API_KEY`
- Header validation: `x-api-key`

### **CORS**
- Configured for development (`allow_origins=["*"]`)
- Should be restricted in production

### **Input Validation**
- Pydantic models for all request bodies
- Type checking and constraints
- Error messages with guidance

---

**Status:** ✅ Production Ready
**Last Updated:** 2026-02-08
