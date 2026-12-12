import os
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

from backend.app.anomaly import detect_service_anomalies
from backend.app.sentiment import ReviewPredictor

load_dotenv(dotenv_path=".env")

APP_NAME = os.getenv("APP_NAME", "SignalOps")
API_V1_PREFIX = os.getenv("API_V1_PREFIX", "/api/v1")
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app = FastAPI(title=APP_NAME, version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_predictor: ReviewPredictor | None = None


def get_predictor() -> ReviewPredictor:
    global _predictor
    if _predictor is None:
        _predictor = ReviewPredictor()
    return _predictor


class TelemetryCreate(BaseModel):
    service_name: str = Field(..., min_length=1, max_length=100)
    cpu_percent: float = Field(..., ge=0, le=100)
    memory_percent: float = Field(..., ge=0, le=100)
    latency_ms: float = Field(..., ge=0)
    error_rate: float = Field(..., ge=0, le=1)


class ReviewPredictRequest(BaseModel):
    review_comment_title: str | None = Field(default=None, max_length=300)
    review_comment_message: str | None = Field(default=None, max_length=4000)


def get_connection() -> psycopg.Connection:
    raw_url = os.getenv("DATABASE_URL")
    if not raw_url:
        raise RuntimeError("DATABASE_URL is not configured in .env")
    pg_url = raw_url.replace("postgresql+psycopg://", "postgresql://", 1)
    return psycopg.connect(pg_url, row_factory=dict_row)


@app.get("/")
def root() -> dict:
    return {
        "service": APP_NAME,
        "status": "running",
        "docs": "/docs",
        "endpoints": {
            "health": f"{API_V1_PREFIX}/health",
            "telemetry": f"{API_V1_PREFIX}/telemetry",
            "anomalies": f"{API_V1_PREFIX}/telemetry/anomalies",
            "analytics_overview": f"{API_V1_PREFIX}/analytics/overview",
            "predict_review": f"{API_V1_PREFIX}/analytics/predict-review",
        },
    }


@app.get(f"{API_V1_PREFIX}/health")
def health_check() -> dict:
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
        return {"status": "ok", "service": APP_NAME, "database": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Database check failed: {exc}") from exc


@app.get(f"{API_V1_PREFIX}/telemetry")
def list_telemetry(
    service_name: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
) -> dict:
    with get_connection() as conn:
        if service_name:
            rows = conn.execute(
                """
                SELECT id, recorded_at, service_name, cpu_percent, memory_percent, latency_ms, error_rate
                FROM system_telemetry
                WHERE service_name = %s
                ORDER BY recorded_at DESC, id DESC
                LIMIT %s
                """,
                (service_name, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, recorded_at, service_name, cpu_percent, memory_percent, latency_ms, error_rate
                FROM system_telemetry
                ORDER BY recorded_at DESC, id DESC
                LIMIT %s
                """,
                (limit,),
            ).fetchall()
    return {"count": len(rows), "items": rows}


@app.post(f"{API_V1_PREFIX}/telemetry", status_code=201)
def create_telemetry(payload: TelemetryCreate) -> dict:
    with get_connection() as conn:
        row = conn.execute(
            """
            INSERT INTO system_telemetry
                (service_name, cpu_percent, memory_percent, latency_ms, error_rate)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, recorded_at, service_name, cpu_percent, memory_percent, latency_ms, error_rate
            """,
            (
                payload.service_name,
                payload.cpu_percent,
                payload.memory_percent,
                payload.latency_ms,
                payload.error_rate,
            ),
        ).fetchone()
        conn.commit()
    return {"item": row}


@app.get(f"{API_V1_PREFIX}/telemetry/anomalies")
def get_telemetry_anomalies(
    service_name: str | None = Query(default=None),
    window_per_service: int = Query(default=50, ge=5, le=500),
) -> dict:
    with get_connection() as conn:
        if service_name:
            raw_rows = conn.execute(
                """
                SELECT id, recorded_at, service_name, cpu_percent, memory_percent, latency_ms, error_rate
                FROM system_telemetry
                WHERE service_name = %s
                ORDER BY recorded_at DESC, id DESC
                LIMIT %s
                """,
                (service_name, window_per_service),
            ).fetchall()
        else:
            raw_rows = conn.execute(
                """
                SELECT id, recorded_at, service_name, cpu_percent, memory_percent, latency_ms, error_rate
                FROM system_telemetry
                ORDER BY recorded_at DESC, id DESC
                LIMIT %s
                """,
                (window_per_service * 10,),
            ).fetchall()

        gmv_row = conn.execute(
            """
            SELECT COALESCE(SUM(price + freight_value), 0)::float AS gmv
            FROM olist_order_items
            """
        ).fetchone()

    reference_gmv = float(gmv_row["gmv"]) if gmv_row else 0.0

    grouped: dict[str, list[dict]] = {}
    for r in reversed(raw_rows):
        grouped.setdefault(r["service_name"], []).append(dict(r))

    anomalies: list[dict] = []
    total_evaluated = 0
    for svc, svc_rows in grouped.items():
        total_evaluated += len(svc_rows)
        scored = detect_service_anomalies(svc_rows, reference_gmv=reference_gmv)
        for item in scored:
            if item["is_anomaly"]:
                anomalies.append(item)

    anomalies.sort(key=lambda x: (str(x["recorded_at"]), x["id"]), reverse=True)
    total_revenue_at_risk = round(
        sum(float(item["estimated_revenue_at_risk"]) for item in anomalies), 2
    )

    return {
        "evaluated_samples": total_evaluated,
        "anomaly_count": len(anomalies),
        "reference_gmv": reference_gmv,
        "total_revenue_at_risk": total_revenue_at_risk,
        "anomalies": anomalies,
    }


@app.post(f"{API_V1_PREFIX}/analytics/predict-review")
def predict_review(payload: ReviewPredictRequest) -> dict:
    try:
        predictor = get_predictor()
        return predictor.predict(
            title=payload.review_comment_title,
            message=payload.review_comment_message,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="Review model artifacts not found. Run backend.scripts.train_review_model first.",
        ) from exc


@app.get(f"{API_V1_PREFIX}/analytics/overview")
def analytics_overview() -> dict:
    with get_connection() as conn:
        order_stats = conn.execute(
            """
            SELECT
                COUNT(*)::int AS total_orders,
                COUNT(*) FILTER (
                    WHERE order_delivered_customer_date IS NOT NULL
                      AND order_estimated_delivery_date IS NOT NULL
                      AND order_delivered_customer_date > order_estimated_delivery_date
                )::int AS late_deliveries
            FROM olist_orders
            """
        ).fetchone()

        revenue_stats = conn.execute(
            """
            SELECT
                COALESCE(SUM(price + freight_value), 0)::float AS gross_merchandise_value
            FROM olist_order_items
            """
        ).fetchone()

        review_stats = conn.execute(
            """
            SELECT
                ROUND(COALESCE(AVG(review_score), 0)::numeric, 2)::float AS avg_review_score
            FROM olist_order_reviews
            """
        ).fetchone()

    return {
        "total_orders": order_stats["total_orders"],
        "late_deliveries": order_stats["late_deliveries"],
        "gross_merchandise_value": revenue_stats["gross_merchandise_value"],
        "avg_review_score": review_stats["avg_review_score"],
    }