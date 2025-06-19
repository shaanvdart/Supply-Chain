# Schema Registry

This directory stores historical versions of your `schema.yaml` for reproducibility, audit, and drift detection.

- Place each new version as `schema_v<date>.yaml` (e.g., `schema_v20250619.yaml`).
- The latest schema should always be copied to `../configs/schema.yaml` for pipeline use.
- Use the provided utilities to compare and detect schema drift.
