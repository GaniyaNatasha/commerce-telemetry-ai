import { useEffect, useState } from "react";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

export default function App() {
  const [health, setHealth] = useState(null);
  const [overview, setOverview] = useState(null);
  const [telemetry, setTelemetry] = useState([]);
  const [anomalies, setAnomalies] = useState([]);
  const [anomalyMeta, setAnomalyMeta] = useState({
    evaluated_samples: 0,
    anomaly_count: 0,
    reference_gmv: 0,
    total_revenue_at_risk: 0,
  });

  const [serviceName, setServiceName] = useState("order-service");
  const [cpuPercent, setCpuPercent] = useState("92.5");
  const [memoryPercent, setMemoryPercent] = useState("88.0");
  const [latencyMs, setLatencyMs] = useState("1450.0");
  const [errorRate, setErrorRate] = useState("0.085");

  const [reviewTitle, setReviewTitle] = useState("entrega atrasada");
  const [reviewMessage, setReviewMessage] = useState(
    "pedido demorou demais e chegou fora do prazo"
  );
  const [reviewPrediction, setReviewPrediction] = useState(null);
  const [predictingReview, setPredictingReview] = useState(false);

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function loadDashboard() {
    setLoading(true);
    setError("");
    try {
      const [healthRes, overviewRes, telemetryRes, anomaliesRes] =
        await Promise.all([
          fetch(`${API_BASE_URL}/api/v1/health`),
          fetch(`${API_BASE_URL}/api/v1/analytics/overview`),
          fetch(`${API_BASE_URL}/api/v1/telemetry?limit=25`),
          fetch(`${API_BASE_URL}/api/v1/telemetry/anomalies`),
        ]);

      if (
        !healthRes.ok ||
        !overviewRes.ok ||
        !telemetryRes.ok ||
        !anomaliesRes.ok
      ) {
        throw new Error(
          `API request failed (health=${healthRes.status}, overview=${overviewRes.status}, telemetry=${telemetryRes.status}, anomalies=${anomaliesRes.status})`
        );
      }

      const [healthData, overviewData, telemetryData, anomaliesData] =
        await Promise.all([
          healthRes.json(),
          overviewRes.json(),
          telemetryRes.json(),
          anomaliesRes.json(),
        ]);

      setHealth(healthData);
      setOverview(overviewData);
      setTelemetry(telemetryData.items || []);
      setAnomalies(anomaliesData.anomalies || []);
      setAnomalyMeta({
        evaluated_samples: anomaliesData.evaluated_samples ?? 0,
        anomaly_count: anomaliesData.anomaly_count ?? 0,
        reference_gmv: anomaliesData.reference_gmv ?? 0,
        total_revenue_at_risk: anomaliesData.total_revenue_at_risk ?? 0,
      });
    } catch (err) {
      setError(err.message || "Failed to load SignalOps data");
    } finally {
      setLoading(false);
    }
  }

  async function postTelemetrySample(payload) {
    setSubmitting(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/telemetry`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const detail = await res.text();
        throw new Error(`Failed to record telemetry (${res.status}): ${detail}`);
      }
      await loadDashboard();
    } catch (err) {
      setError(err.message || "Telemetry submission failed");
    } finally {
      setSubmitting(false);
    }
  }

  function handleFormSubmit(e) {
    e.preventDefault();
    postTelemetrySample({
      service_name: serviceName.trim() || "order-service",
      cpu_percent: Number(cpuPercent),
      memory_percent: Number(memoryPercent),
      latency_ms: Number(latencyMs),
      error_rate: Number(errorRate),
    });
  }

  function handleQuickSpike() {
    postTelemetrySample({
      service_name: "order-service",
      cpu_percent: 94.0,
      memory_percent: 89.5,
      latency_ms: 1620.0,
      error_rate: 0.09,
    });
  }

  async function runReviewPrediction(titleVal, messageVal) {
    setPredictingReview(true);
    setError("");
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/analytics/predict-review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          review_comment_title: titleVal,
          review_comment_message: messageVal,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || `Prediction failed (${res.status})`);
      }
      setReviewPrediction(data);
    } catch (err) {
      setError(err.message || "Failed to predict review sentiment");
    } finally {
      setPredictingReview(false);
    }
  }

  function handleReviewSubmit(e) {
    e.preventDefault();
    runReviewPrediction(reviewTitle, reviewMessage);
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-6 md:p-10">
      <div className="max-w-6xl mx-auto space-y-8">
        <header className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-800 pb-6">
          <div>
            <p className="text-xs uppercase tracking-widest text-emerald-400 font-semibold">
              Intelligent Business &amp; Operational Monitoring
            </p>
            <h1 className="text-3xl font-bold tracking-tight mt-1">
              SignalOps Control Plane
            </h1>
          </div>

          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-2 rounded-full bg-slate-900 border border-slate-800 px-3.5 py-1.5 text-sm">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  health?.status === "ok" ? "bg-emerald-400" : "bg-amber-400"
                }`}
              />
              {health?.status === "ok"
                ? `API + ${health.database}`
                : "Checking status..."}
            </span>

            <button
              type="button"
              onClick={loadDashboard}
              className="rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold px-4 py-2 text-sm transition cursor-pointer"
            >
              Refresh
            </button>
          </div>
        </header>

        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 p-4 text-rose-200 text-sm">
            {error}
          </div>
        )}

        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-xl bg-slate-900 border border-slate-800 p-5">
            <p className="text-xs uppercase tracking-wider text-slate-400">
              Total Orders
            </p>
            <p className="text-2xl font-bold mt-2">
              {loading ? "..." : overview?.total_orders ?? 0}
            </p>
          </div>

          <div className="rounded-xl bg-slate-900 border border-slate-800 p-5">
            <p className="text-xs uppercase tracking-wider text-slate-400">
              Late Deliveries
            </p>
            <p className="text-2xl font-bold mt-2 text-amber-300">
              {loading ? "..." : overview?.late_deliveries ?? 0}
            </p>
          </div>

          <div className="rounded-xl bg-slate-900 border border-slate-800 p-5">
            <p className="text-xs uppercase tracking-wider text-slate-400">
              Gross Merchandise Value
            </p>
            <p className="text-2xl font-bold mt-2 text-emerald-300">
              {loading
                ? "..."
                : Number(overview?.gross_merchandise_value ?? 0).toFixed(2)}
            </p>
          </div>

          <div className="rounded-xl bg-slate-900 border border-slate-800 p-5">
            <p className="text-xs uppercase tracking-wider text-slate-400">
              Active Anomalies
            </p>
            <p className="text-2xl font-bold mt-2 text-rose-400">
              {loading ? "..." : anomalyMeta.anomaly_count}
            </p>
            <p className="text-xs text-slate-400 mt-1">
              across {anomalyMeta.evaluated_samples} samples
            </p>
          </div>
        </section>

        <section className="rounded-xl bg-slate-900 border border-slate-800 p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">
                Detected Telemetry Anomalies
              </h2>
              <p className="text-xs text-slate-400">
                Modified Z-score (Median/MAD) + Isolation Forest | Reference GMV:{" "}
                {Number(anomalyMeta.reference_gmv).toFixed(2)} | Est. Revenue at
                Risk:{" "}
                <span className="text-amber-300 font-semibold">
                  {Number(anomalyMeta.total_revenue_at_risk).toFixed(2)}
                </span>
              </p>
            </div>
            <button
              type="button"
              disabled={submitting}
              onClick={handleQuickSpike}
              className="rounded-lg bg-rose-500 hover:bg-rose-400 disabled:opacity-50 text-white font-semibold px-4 py-2 text-sm transition cursor-pointer"
            >
              {submitting ? "Sending..." : "Simulate Latency Spike"}
            </button>
          </div>

          {anomalies.length === 0 ? (
            <p className="text-sm text-slate-400">
              No anomalies flagged in recent telemetry samples.
            </p>
          ) : (
            <div className="space-y-3">
              {anomalies.map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg border border-rose-500/30 bg-rose-950/20 p-4 flex flex-col md:flex-row md:items-center md:justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-100">
                        {item.service_name}
                      </span>
                      <span
                        className={`text-xs uppercase font-bold px-2 py-0.5 rounded ${
                          item.severity === "critical"
                            ? "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                            : "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                        }`}
                      >
                        {item.severity}
                      </span>
                      <span className="text-xs text-slate-400">
                        max mod-z: {item.max_modified_z}
                      </span>
                    </div>
                    <p className="text-xs text-rose-200">
                      {(item.reasons || []).join(" | ")}
                    </p>
                  </div>
                  <div className="text-xs text-slate-300 md:text-right">
                    <p className="text-amber-300 font-semibold">
                      Est. GMV at Risk:{" "}
                      {Number(item.estimated_revenue_at_risk ?? 0).toFixed(2)}
                    </p>
                    <p className="text-slate-400">Event #{item.id}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl bg-slate-900 border border-slate-800 p-6">
          <h2 className="text-lg font-semibold mb-4">
            Ingest Telemetry Sample
          </h2>
          <form
            onSubmit={handleFormSubmit}
            className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3"
          >
            <input
              type="text"
              value={serviceName}
              onChange={(e) => setServiceName(e.target.value)}
              placeholder="service_name"
              className="rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
            />
            <input
              type="number"
              step="0.1"
              value={cpuPercent}
              onChange={(e) => setCpuPercent(e.target.value)}
              placeholder="CPU %"
              className="rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
            />
            <input
              type="number"
              step="0.1"
              value={memoryPercent}
              onChange={(e) => setMemoryPercent(e.target.value)}
              placeholder="Memory %"
              className="rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
            />
            <input
              type="number"
              step="0.1"
              value={latencyMs}
              onChange={(e) => setLatencyMs(e.target.value)}
              placeholder="Latency ms"
              className="rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
            />
            <input
              type="number"
              step="0.001"
              value={errorRate}
              onChange={(e) => setErrorRate(e.target.value)}
              placeholder="Error rate"
              className="rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-slate-950 font-semibold px-4 py-2 text-sm transition cursor-pointer"
            >
              {submitting ? "Saving..." : "Record Sample"}
            </button>
          </form>
        </section>

        <section className="rounded-xl bg-slate-900 border border-slate-800 p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">
                Customer Review Sentiment &amp; Rating Predictor
              </h2>
              <p className="text-xs text-slate-400">
                TF-IDF (word + char n-grams) + LogisticRegression trained on Olist reviews
              </p>
            </div>
            <button
              type="button"
              disabled={predictingReview}
              onClick={() => {
                const sampleTitle = "nao entregue";
                const sampleMsg = "produto atrasado e sem resposta do suporte";
                setReviewTitle(sampleTitle);
                setReviewMessage(sampleMsg);
                runReviewPrediction(sampleTitle, sampleMsg);
              }}
              className="rounded-lg bg-amber-500 hover:bg-amber-400 disabled:opacity-50 text-slate-950 font-semibold px-4 py-2 text-sm transition cursor-pointer"
            >
              {predictingReview ? "Scoring..." : "Test Delay Complaint"}
            </button>
          </div>

          <form
            onSubmit={handleReviewSubmit}
            className="grid grid-cols-1 md:grid-cols-6 gap-3"
          >
            <input
              type="text"
              value={reviewTitle}
              onChange={(e) => setReviewTitle(e.target.value)}
              placeholder="Review title (optional)"
              className="md:col-span-2 rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
            />
            <input
              type="text"
              value={reviewMessage}
              onChange={(e) => setReviewMessage(e.target.value)}
              placeholder="Review comment message"
              className="md:col-span-3 rounded-lg bg-slate-950 border border-slate-700 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={predictingReview}
              className="rounded-lg bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-slate-950 font-semibold px-4 py-2 text-sm transition cursor-pointer"
            >
              {predictingReview ? "Predicting..." : "Predict"}
            </button>
          </form>

          {reviewPrediction && (
            <div className="rounded-lg border border-slate-700 bg-slate-950/70 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs uppercase font-bold px-2.5 py-0.5 rounded bg-slate-800 text-emerald-300 border border-slate-700">
                    Sentiment: {reviewPrediction.sentiment}
                  </span>
                  <span className="text-xs uppercase font-bold px-2.5 py-0.5 rounded bg-slate-800 text-amber-300 border border-slate-700">
                    Predicted Rating: {reviewPrediction.predicted_rating} / 5
                  </span>
                </div>
                <p className="text-xs text-slate-400">
                  Input: &ldquo;{reviewPrediction.text_used}&rdquo;
                </p>
              </div>
              <div className="text-xs text-slate-300 sm:text-right">
                <p>
                  Sentiment conf:{" "}
                  {(Number(reviewPrediction.sentiment_confidence) * 100).toFixed(1)}%
                </p>
                <p className="text-slate-400">
                  Rating conf:{" "}
                  {(Number(reviewPrediction.rating_confidence) * 100).toFixed(1)}%
                </p>
              </div>
            </div>
          )}
        </section>

        <section className="rounded-xl bg-slate-900 border border-slate-800 overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
            <h2 className="text-lg font-semibold">Service Telemetry</h2>
            <span className="text-xs text-slate-400">
              {telemetry.length} records
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-950/60 text-slate-400 uppercase text-xs">
                <tr>
                  <th className="px-6 py-3">Service</th>
                  <th className="px-6 py-3">CPU %</th>
                  <th className="px-6 py-3">Memory %</th>
                  <th className="px-6 py-3">Latency (ms)</th>
                  <th className="px-6 py-3">Error Rate</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {telemetry.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-800/40">
                    <td className="px-6 py-3.5 font-medium text-slate-100">
                      {row.service_name}
                    </td>
                    <td className="px-6 py-3.5">{row.cpu_percent}%</td>
                    <td className="px-6 py-3.5">{row.memory_percent}%</td>
                    <td className="px-6 py-3.5">{row.latency_ms}</td>
                    <td className="px-6 py-3.5">{row.error_rate}</td>
                  </tr>
                ))}
                {!loading && telemetry.length === 0 && (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-6 py-6 text-center text-slate-400"
                    >
                      No telemetry rows found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
}