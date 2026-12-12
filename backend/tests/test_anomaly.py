from backend.app.anomaly import detect_service_anomalies, estimate_revenue_at_risk


def _make_row(
    idx: int,
    cpu: float,
    mem: float,
    lat: float,
    err: float,
    service_name: str = "order-service",
) -> dict:
    return {
        "id": idx,
        "recorded_at": f"2026-12-12T16:00:{idx:02d}",
        "service_name": service_name,
        "cpu_percent": cpu,
        "memory_percent": mem,
        "latency_ms": lat,
        "error_rate": err,
    }


def test_empty_input():
    assert detect_service_anomalies([]) == []


def test_normal_baseline_has_no_anomalies():
    rows = [
        _make_row(1, 45.0, 60.0, 120.0, 0.002),
        _make_row(2, 46.5, 61.0, 125.0, 0.0025),
        _make_row(3, 44.0, 59.5, 118.0, 0.0018),
        _make_row(4, 47.0, 62.0, 130.0, 0.0022),
    ]
    scored = detect_service_anomalies(rows, reference_gmv=1000.0)
    assert all(not r["is_anomaly"] for r in scored)
    assert all(r["severity"] == "normal" for r in scored)
    assert all(r["estimated_revenue_at_risk"] == 0.0 for r in scored)


def test_critical_spike_flagged_with_revenue_at_risk():
    rows = [
        _make_row(1, 45.0, 60.0, 120.0, 0.002),
        _make_row(2, 46.0, 61.0, 122.0, 0.002),
        _make_row(3, 44.5, 59.0, 119.0, 0.002),
        _make_row(4, 94.0, 89.5, 1620.0, 0.09),
    ]
    scored = detect_service_anomalies(rows, reference_gmv=1000.0)
    assert scored[-1]["is_anomaly"] is True
    assert scored[-1]["severity"] == "critical"
    assert scored[-1]["estimated_revenue_at_risk"] > 0.0


def test_service_weight_scales_revenue_at_risk():
    order_risk = estimate_revenue_at_risk(
        service_name="order-service",
        severity="critical",
        error_rate=0.08,
        latency_ms=1400.0,
        reference_gmv=1000.0,
    )
    ml_risk = estimate_revenue_at_risk(
        service_name="ml-scoring",
        severity="critical",
        error_rate=0.08,
        latency_ms=1400.0,
        reference_gmv=1000.0,
    )
    assert order_risk > ml_risk > 0.0


def test_isolation_forest_runs_on_larger_window():
    rows = [
        _make_row(i, 40.0 + (i % 4), 58.0 + (i % 3), 110.0 + (i % 5) * 4, 0.002)
        for i in range(1, 13)
    ]
    rows.append(_make_row(13, 91.0, 87.0, 1400.0, 0.075))
    scored = detect_service_anomalies(rows, reference_gmv=500.0)
    assert scored[-1]["is_anomaly"] is True
    assert scored[-1]["severity"] == "critical"