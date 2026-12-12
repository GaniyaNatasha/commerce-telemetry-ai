from typing import Any
import numpy as np
from sklearn.ensemble import IsolationForest

METRICS = ["cpu_percent", "memory_percent", "latency_ms", "error_rate"]

SERVICE_IMPACT_WEIGHTS: dict[str, float] = {
    "order-service": 1.0,
    "api-gateway": 0.85,
    "payment-service": 1.0,
    "ml-scoring": 0.45,
}


def _modified_z_scores(values: np.ndarray) -> np.ndarray:
    median = np.median(values)
    mad = np.median(np.abs(values - median))
    if mad == 0:
        std = np.std(values)
        if std == 0:
            return np.zeros_like(values, dtype=float)
        return np.abs(values - median) / std
    # 0.6745 scales MAD to match standard deviation for normal distributions
    return 0.6745 * np.abs(values - median) / mad


def estimate_revenue_at_risk(
    service_name: str,
    severity: str,
    error_rate: float,
    latency_ms: float,
    reference_gmv: float,
) -> float:
    """
    Estimates GMV exposure for an anomalous telemetry event by combining
    service checkout criticality, observed error rate, and latency penalty.
    """
    if severity == "normal" or reference_gmv <= 0:
        return 0.0

    service_weight = SERVICE_IMPACT_WEIGHTS.get(service_name, 0.5)
    latency_penalty = min(max((latency_ms - 300.0) / 2000.0, 0.0), 0.25)
    severity_floor = 0.05 if severity == "critical" else 0.02

    exposure_ratio = min(
        service_weight * max(error_rate + latency_penalty, severity_floor),
        0.50,
    )
    return round(reference_gmv * exposure_ratio, 2)


def detect_service_anomalies(
    rows: list[dict[str, Any]],
    reference_gmv: float = 0.0,
) -> list[dict[str, Any]]:
    """
    Takes telemetry rows for a single service ordered oldest-to-newest
    and returns enriched records with anomaly flags, scores, reasons,
    and estimated revenue at risk.
    """
    if not rows:
        return []

    n = len(rows)
    metric_arrays = {
        m: np.array([float(r[m]) for r in rows], dtype=float) for m in METRICS
    }
    mod_z_by_metric = {m: _modified_z_scores(arr) for m, arr in metric_arrays.items()}

    iso_preds = np.ones(n, dtype=int)
    if n >= 8:
        X = np.column_stack([metric_arrays[m] for m in METRICS])
        model = IsolationForest(contamination=0.15, random_state=42)
        iso_preds = model.fit_predict(X)  # -1 = anomaly, 1 = normal

    results: list[dict[str, Any]] = []
    for idx, row in enumerate(rows):
        reasons: list[str] = []
        max_z = 0.0

        for m in METRICS:
            z_val = float(mod_z_by_metric[m][idx])
            median_val = float(np.median(metric_arrays[m]))
            curr_val = float(metric_arrays[m][idx])
            if z_val > max_z:
                max_z = z_val

            if z_val >= 3.0 and (median_val == 0 or curr_val > median_val * 1.25):
                reasons.append(
                    f"{m}={curr_val:.2f} (mod-z={z_val:.2f}, median={median_val:.2f})"
                )

        is_iso_outlier = bool(iso_preds[idx] == -1)
        if is_iso_outlier and not reasons:
            reasons.append("multi-metric pattern flagged by IsolationForest")

        if n < 8 and not reasons:
            lat = float(row["latency_ms"])
            err = float(row["error_rate"])
            cpu = float(row["cpu_percent"])
            if lat >= 500.0 or err >= 0.05 or cpu >= 90.0:
                reasons.append(
                    f"threshold breach (cpu={cpu:.1f}%, latency={lat:.1f}ms, err={err:.4f})"
                )
                max_z = max(max_z, 3.2)

        is_anomaly = len(reasons) > 0
        if not is_anomaly:
            severity = "normal"
        elif max_z >= 4.5 or float(row["error_rate"]) >= 0.05:
            severity = "critical"
        else:
            severity = "warning"

        rev_at_risk = (
            estimate_revenue_at_risk(
                service_name=str(row["service_name"]),
                severity=severity,
                error_rate=float(row["error_rate"]),
                latency_ms=float(row["latency_ms"]),
                reference_gmv=reference_gmv,
            )
            if is_anomaly
            else 0.0
        )

        results.append(
            {
                **row,
                "is_anomaly": is_anomaly,
                "severity": severity,
                "max_modified_z": round(max_z, 2),
                "estimated_revenue_at_risk": rev_at_risk,
                "reasons": reasons,
            }
        )

    return results