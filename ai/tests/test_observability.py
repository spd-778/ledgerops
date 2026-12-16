"""Observability config contracts: rules/dashboard parse and stay in sync."""
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
OBS = ROOT / "k8s/observability"


def test_ai_alert_rules_parse_and_cover_required_signals():
    rules = yaml.safe_load((OBS / "ai-prometheus-rules.yaml").read_text())
    alerts = {r["alert"]: r["expr"] for g in rules["groups"]
              for r in g["rules"] if "alert" in r}
    records = {r["record"] for g in rules["groups"]
               for r in g["rules"] if "record" in r}
    # error rate, latency, prediction volume, drift, RAG, degraded mode
    assert {"LedgerOpsAiServiceDown", "LedgerOpsAiHighErrorRate",
            "LedgerOpsAiHighPredictionLatency", "LedgerOpsAiNoPredictions",
            "LedgerOpsAiFeatureDrift", "LedgerOpsAiRagRefusalSpike",
            "LedgerOpsAiModelDegraded"} <= set(alerts)
    assert "ledgerops_ai_drift_large_shift_features" in alerts[
        "LedgerOpsAiFeatureDrift"]
    assert {"ledgerops:ai_prediction_rate_5m",
            "ledgerops:ai_prediction_p95_latency_5m"} <= records


def test_embedded_rules_match_standalone_and_scrape_job_exists():
    cm = yaml.safe_load((OBS / "prometheus-rules.yaml").read_text())
    assert cm["data"]["ai-prometheus-rules.yaml"] == (
        OBS / "ai-prometheus-rules.yaml").read_text()
    for fname in ("prometheus.yaml", "prometheus-config.yaml"):
        assert "job_name: ai-service" in (OBS / fname).read_text(), fname


def test_ai_grafana_dashboard_json():
    dash = json.loads((OBS / "grafana/ai-dashboard.json").read_text())
    assert dash["uid"] == "ledgerops-ai"
    exprs = " ".join(t["expr"] for p in dash["panels"] for t in p["targets"])
    for metric in ("ledgerops_ai_predictions_total",
                   "ledgerops_ai_rag_requests_total",
                   "ledgerops_ai_drift_large_shift_features",
                   "ledgerops_ai_model_loaded"):
        assert metric in exprs, metric
