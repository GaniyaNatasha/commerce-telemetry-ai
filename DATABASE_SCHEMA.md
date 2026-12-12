# SignalOps Database Schema Overview

## Business Operations (Olist)
- `olist_customers`, `olist_sellers`, `olist_products`, `product_category_translation`
- `olist_orders`, `olist_order_items`, `olist_order_payments`, `olist_order_reviews`, `olist_geolocation`

## Technical Operations & Platform Tables
- `telemetry_metrics` (includes `is_synthetic` and `injected_anomaly_type`)
- `detected_anomalies`
- `forecasts`
- `model_predictions`
- `model_evaluations`
- `ingestion_runs`
