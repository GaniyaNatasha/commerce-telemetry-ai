# SignalOps Architecture

- **Frontend:** React + Vite + Tailwind CSS + Recharts (`frontend/src/`).
- **Backend:** FastAPI + Pydantic + SQLAlchemy + PostgreSQL (`backend/app/`).
- **Core Modules:** Business Intelligence, Anomaly Detection, Root Cause Investigation, Forecasting, ML Model Monitoring, and AI Investigation Assistant.
- **Guardrails:** Separate business and technical environments; non-causal framing for correlations/attributions; read-only/allowlisted analytical queries for the assistant; no fabricated metrics.
