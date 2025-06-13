#  Data Validation Notes – Supply Chain Forecasting

This document outlines the validation checks, design assumptions, and known limitations of the data preprocessing and validation pipeline used for the Supply Chain & Demand Forecasting model.

---

##  Validation Checks Implemented

| Area                        | Description                                                                 |
|-----------------------------|-----------------------------------------------------------------------------|
| Missing Data                | Checks for missing critical columns and null values                         |
| Duplicates                  | Identifies and removes duplicate rows                                       |
| Date Parsing                | Parses and validates the `order date (DateOrders)` column                   |
| Outlier Detection           | Uses IQR to detect outliers in numeric columns like `Benefit per order`     |
| Categorical Encoding        | Label encodes `Type`, `Category Name`, etc. and verifies inverse mapping     |
| Numerical Scaling           | Applies both MinMax and Standard scaling to numeric features                |
| Join Validation             | Simulates merge checks (e.g., aggregating `Sales per customer` by City)     |
| Reconciliation              | Compares record count and column sums before and after transformations      |
| Logging & Alerting          | Logs all checks and writes alerts for anomalies to `logs/anomaly_alerts.log`|

---

##  Design Assumptions

- `DataCoSupplyChainDataset.csv` is assumed to follow the expected schema (`CRITICAL_COLS`) listed in the script.
- Columns such as `Benefit per order` and `Sales per customer` are considered numeric and used in all outlier and scaling checks.
- Categorical columns are assumed to be string-encoded with no mixed types.
- Encoding and schema outputs are saved under `logs/` for easy reference.

---

##  Known Limitations

- **Synthetic Dataset**: The dataset appears to be synthetic or anonymized (DataCo is not a real company). While it's useful for prototyping, results may not reflect real-world complexity.
- **Hardcoded Paths**: Paths to the dataset and logs are currently hardcoded. This should be replaced with `.env` configuration or `config.yaml`.
- **No External API Validation**: Data is static and local; no external/public API validation for freshness or consistency is implemented yet.
- **Minimal Schema Enforcement**: While inferred schema is saved, it's not enforced using Pydantic or similar schema validation libraries (yet).
- **Join Validations**: Merge correctness is only checked for customer city vs. sales. Other complex joins (e.g., calendar, product hierarchy) are not yet tested.

---

##  Outputs

- `logs/data_validation.log`: Step-by-step logging
- `logs/anomaly_alerts.log`: Alerts for major issues (e.g., excessive outliers)
- `logs/schema_definition.json`: Inferred data schema
- `logs/encoding_map.json`: Categorical encoding maps
- `logs/validation_report.json`: Summary of all validation checks

---

##  Next Steps (Planned)

- Switch to Hydra-based configuration
- Integrate Pydantic models for schema enforcement
- Add automated tests to CI/CD
- Replace hardcoded constants with environment-based configuration

