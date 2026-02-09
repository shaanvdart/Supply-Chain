# 📘 Supply Chain Intelligent Forecasting - Product Documentation

## 📋 Table of Contents
1. [Product Objective & Usecase](#1-product-objective--usecase)
2. [Technology Stack](#2-technology-stack)
3. [System Architecture](#3-system-architecture)
4. [Key Features & Workflows](#4-key-features--workflows)
5. [Repository Structure & Setup](#5-repository-structure--setup)
6. [Future Roadmap](#6-future-roadmap)

---

## 1. Product Objective & Usecase

**Product Name:** GenAI Supply Chain Intelligent Forecasting Dashboard

### **Executive Summary**
The **GenAI Supply Chain Intelligent Forecasting Dashboard** is designed to transform supply chain planning from a reactive, spreadsheet-heavy process into a proactive, AI-driven strategy. By leveraging historical data, statistical algorithms, and machine learning, the system provides high-precision demand forecasts that adapt to market volatility, promotional events, and complex customer behaviors.

### **Core Usecases & Business Value**

#### **1. Promotional Impact Analysis (Lift vs. Base)**
*   **The Challenge:** Retailers often struggle to distinguish between "true baseline demand" and temporary "promotional lift." This leads to post-promotion overstocking (inventory overhang) or understocking during the event (lost sales).
*   **The Solution:** The system uses advanced time-series analysis to decouple baseline demand from promotional spikes.
*   **Business Impact:**
    *   **Reduce Inventory Carrying Costs:** By accurately predicting the drop in demand post-promotion.
    *   **Maximize Revenue:** By ensuring sufficient stock is available during the peak of the campaign.

#### **2. "What-If" Scenario Simulation**
*   **The Challenge:** Supply chains are vulnerable to external shocks (e.g., sudden inflation, competitor price wars), and planners often lack tools to model these impacts in real-time.
*   **The Solution:** An interactive **Scenario Engine** allows users to simulate market conditions instantly.
    *   *Scenario A:* "Inflation rises by 5% and price sensitivity increases."
    *   *Scenario B:* "Competitor enters the market, reducing our share by 10%."
*   **Business Impact:** Enables **Agile Decision Making**, allowing executives to prepare contingency plans before disruptions occur.

#### **3. Granular Multi-Level Forecasting**
*   **The Challenge:** High-level "National" forecasts mask regional disparities. A correct national number might hide the fact that the South is out of stock while the North is overflowing.
*   **The Solution:** Deep-dive capabilities allow drilling from **National** → **Brand** → **SKU** → **Location** (e.g., "Chicago Warehouse").
*   **Business Impact:** **Optimized Allocation**, ensuring the right product is in the right place at the right time.

#### **4. Customer Order Prediction (Key Account Management)**
*   **The Challenge:** Major B2B clients (e.g., Walmart, Target) order in irregular, large batches. Standard "average-based" models fail to predict these "lumpy" demand patterns.
*   **The Solution:** A dedicated Machine Learning pipeline (using XGBoost/LightGBM) predicts specific order quantities and dates for key accounts.
*   **Business Impact:** **Improved Service Levels** (OTIF - On Time In Full) and reduced expedited shipping costs.

---

## 2. Technology Stack

A modern, scalable architecture designed for high performance and interactivity.

### **Frontend (User Interface)**
*   **Core Framework:** **React.js (v18.3.1)** - Component-based architecture for modularity.
*   **Visualization Engines:**
    *   **Recharts (v3.2.1):** Chosen for its composable API, powering complex Area Charts and interactive Donut graphs.
    *   **Chart.js (v4.5.0):** Utilized for high-performance canvas-based rendering of dense time-series data.
*   **UX & Animations:** **Framer Motion (v12.0.0)** - Provides "Animated Insights" (pulsing indicators, smooth transitions) to guide user attention to anomalies.
*   **Data Processing:** **PapaParse (v5.5.3)** - Enables robust client-side CSV parsing for immediate data export.
*   **Styling:** **CSS3 Custom Properties (Variables)** - Implements a unified design system with HSL color spaces, supporting seamless Dark/Light mode transitions and "Glassmorphism" effects.

### **Backend (API & Intelligence)**
*   **API Framework:** **FastAPI (v0.115.0)** - Selected for its asynchronous capabilities (ASI) and automatic OpenAPI documentation generation.
*   **Server:** **Uvicorn** - A lightning-fast ASGI server ensuring low-latency response times.
*   **Data Engineering:**
    *   **Pandas (v2.2.3):** The primary engine for ETL (Extract, Transform, Load) operations, windowing functions, and time-series resampling.
    *   **NumPy:** Handles high-speed vector operations and statistical distribution generation.

### **Machine Learning & Modeling**
*   **Hybrid Architecture:**
    *   **Statistical Component:** Live API endpoints utilize heuristic algorithms for **Seasonality Detection** (Day-of-Week factors) and **Trend Slope Analysis**.
    *   **ML Component:**
        *   **XGBoost (Extreme Gradient Boosting):** Optimized for regression tasks to capture non-linear demand relationships.
        *   **LightGBM:** Deployed for high-efficiency training on large datasets, specifically for the Customer Order Prediction module (`models/customer_order_model.pkl`).

### **Data Infrastructure**
*   **Storage Strategy:** Local Data Lake (CSV-based) for portability and ease of demonstration, mimicking a "Gold Layer" data warehouse.
*   **Validation:** **Pydantic** - Enforces strict schema validation for all API inputs and outputs, ensuring data integrity.

---

## 3. System Architecture

The system follows a layered architecture pattern:

```mermaid
graph TD
    Client[React Frontend] <--> API[FastAPI Gateway]
    
    subgraph Backend
        API --> Controller[Request Handler]
        Controller --> Service[Business Logic Layer]
        
        Service --> ScenarioEngine[Scenario Engine]
        Service --> Predictor[ML Predictor]
        
        ScenarioEngine --> Pandas[Pandas DataFrame]
        Predictor --> XGBoost[XGBoost Model]
    end
    
    subgraph Data
        Pandas <--> RawCSV[Raw Data / CSV]
        Pandas <--> ProcessedCSV[Processed Data]
    end
```

### **Data Flow**
1.  **Request:** User initiates a forecast request (e.g., "Show me forecasts for SKU-101 in Chicago").
2.  **Processing:** FastAPI receives the request, validates params via Pydantic.
3.  **Intelligence:** The backend service loads historical data into Pandas, applies the selected ML model or Statistical heuristic.
4.  **Simulation:** If a "Scenario" is active (e.g., Inflation +5%), the **Scenario Engine** applies transformation multipliers.
5.  **Response:** The adjusted forecast is returned as JSON to the React frontend for visualization.

---

## 4. Key Features & Workflows

### **A. Primary Dashboard**
*   **Visuals:** Real-time KPI cards (Total Forecast, Avg/Day) and a trend line chart.
*   **Action:** Users can filter by Date Range, SKU, and Location to instantly see the impact on the bottom line.

### **B. Promotional Analysis Tool**
*   **Workflow:**
    1.  Select a product and a potential promotion launch date.
    2.  The system calculates the "Base Demand."
    3.  It adds a "Lifts" layer to show the expected spike.
    4.  **Outcome:** The user sees exactly how much *extra* stock is needed, avoiding cannibalization of regular sales.

### **C. Customer Insight Engine**
*   **Workflow:**
    1.  Select a Key Account (e.g., Walmart).
    2.  The ML model analyzes their past ordering frequency (e.g., "Orders every Tuesday").
    3.  **Outcome:** The system predicts the exact date and quantity of the next Purchase Order (PO).

---

## 5. Repository Structure & Setup

### **Directory Structure**

```text
├── backend/
│   ├── config/             # Configuration for validation rules & env variables
│   ├── data/
│   │   ├── processed/      # Cleaned datasets ("Gold Layer")
│   │   └── raw/            # Raw source data inputs
│   ├── models/             # Serialized ML Models
│   │   ├── customer_order_model.pkl  # LightGBM Model (~23MB)
│   │   ├── supply_chain_model.pkl    # XGBoost Model
│   │   └── utils/                    # Evaluation Scripts (RMSE, MAE)
│   ├── src/
│   │   ├── models/
│   │   │   ├── predict_customer_orders.py  # Forecasting Logic
│   │   │   └── scenario_engine.py          # "What-If" Simulation Logic
│   │   └── pipelines/                      # Data Validation Pipelines
│   ├── forecast_api.py     # Main FastAPI Application
│   └── requirements.txt    # Python dependencies
│
└── frontend/
    ├── src/
    │   ├── components/
    │   │   ├── ControlPanel/   # Filter & Input Components
    │   │   └── views/          # Visualization Views
    │   ├── App.js              # Application Router
    │   └── index.css           # Global Design System
    └── package.json        # Node.js dependencies
```

### **Installation Guide**

#### **Prerequisites**
*   **Node.js** (v16 or higher)
*   **Python** (v3.10 or higher)

#### **1. Backend Setup**
```bash
cd backend
# Create and activate virtual environment
python -m venv venv
# Windows: venv\Scripts\activate | Mac: source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Launch API Server
python -m uvicorn forecast_api:app --reload --port 8001
```

#### **2. Frontend Setup**
```bash
cd frontend
# Install packages
npm install

# Start Development Server
npm start
```
*The dashboard will be available at `http://localhost:3000`*

#### **3. Running Model Evaluations**
To audit the accuracy of the underlying models:
```bash
cd backend
python models/utils/evaluate_model.py
```
*Output: R² Score, RMSE, and Mean Absolute Error (MAE).*

---

## 6. Future Roadmap

1.  **Cloud Migration:** Move from local CSVs to a cloud-native data warehouse (Snowflake/BigQuery).
2.  **Advanced Deep Learning:** Implement LSTM (Long Short-Term Memory) networks for better long-horizon forecasting.
3.  **Authentication:** Add role-based access control (RBAC) for different tiers of supply chain planners.
4.  **ERP Integration:** Direct API connectors to SAP/Oracle for automated write-back of approved forecasts.
