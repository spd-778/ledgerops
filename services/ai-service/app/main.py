"""LedgerOps AI service: fraud risk scoring + RAG investigation assistant.

Run locally from repo root:
  PYTHONPATH=.:services/ai-service uvicorn app.main:app --port 8004
On startup it loads ai/artifacts/model.pkl if present; otherwise it trains
the small synthetic champion (LEDGEROPS_AI_AUTOTRAIN=1, default) or falls
back to the rule-based degraded mode. The score advises a human analyst;
it never approves or rejects a real transaction by itself.
"""
from __future__ import annotations

import hashlib
import json
import os
import pickle
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from prometheus_client import Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

from ai.data import features_from_single
from ai.modeling import predict_one, rule_based_score
from genai.rag import RagAssistant, redact_pii

ROOT = Path(__file__).resolve().parents[3]
ARTIFACT = Path(os.environ.get("LEDGEROPS_MODEL_PATH", ROOT / "ai/artifacts/model.pkl"))
RESULTS = ROOT / "ai/results/experiment_results.json"
STATIC = Path(__file__).parent / "static/index.html"

PREDICTIONS = Counter("ledgerops_ai_predictions_total", "AI predictions", ["band"])
LATENCY = Histogram("ledgerops_ai_prediction_latency_seconds", "Prediction latency")
RAG_REQUESTS = Counter("ledgerops_ai_rag_requests_total", "RAG queries", ["outcome"])
RAG_LATENCY = Histogram("ledgerops_ai_rag_latency_seconds", "RAG query latency")
HTTP_REQUESTS = Counter("ledgerops_ai_http_requests_total", "AI service HTTP requests",
                        ["method", "path", "status"])
MODEL_LOADED = Gauge("ledgerops_ai_model_loaded", "1 if ML artifact loaded, 0 if degraded")
DRIFT_LARGE_SHIFT = Gauge(
    "ledgerops_ai_drift_large_shift_features",
    "Features with PSI > 0.25 in latest drift report (unshifted test period)")

_state: dict = {"artifact": None, "mode": "starting", "rag": None}


def _load_verified_artifact():
    """Unpickle ONLY our own artifact after SHA-256 sidecar verification.
    Pickle can execute code, so an unverified file must never be loaded
    (bandit B301). Returns artifact dict or None if missing/unverified."""
    sidecar = ARTIFACT.with_suffix(ARTIFACT.suffix + ".sha256")
    if not ARTIFACT.exists() or not sidecar.exists():
        return None
    expected = sidecar.read_text().strip()
    actual = hashlib.sha256(ARTIFACT.read_bytes()).hexdigest()
    if actual != expected:
        return None
    with open(ARTIFACT, "rb") as fh:
        return pickle.load(fh)  # nosec B301 hash-verified self-trained artifact


def load_model():
    artifact = _load_verified_artifact()
    if artifact is not None:
        _state["artifact"] = artifact
        _state["mode"] = "ml_model"
    elif os.environ.get("LEDGEROPS_AI_AUTOTRAIN", "1") == "1":
        from ai.train import run as train_run
        train_run(n=int(os.environ.get("LEDGEROPS_AI_TRAIN_N", "12000")))
        _state["artifact"] = _load_verified_artifact()
        _state["mode"] = "ml_model_autotrained" if _state["artifact"] else "degraded_rule_based"
    else:
        _state["mode"] = "degraded_rule_based"
    _state["rag"] = RagAssistant()
    MODEL_LOADED.set(1 if _state["artifact"] is not None else 0)
    _refresh_drift_gauge()


def _refresh_drift_gauge() -> None:
    """Publish drift status from mlops/drift_report.json (written by
    `python -m ai.drift`). Missing report -> gauge stays at last value/0;
    we never invent a drift number."""
    try:
        report = json.loads((ROOT / "mlops/drift_report.json").read_text())
        flagged = (report.get("unshifted_test") or {}).get(
            "large_shift_features_psi_gt_0_25") or []
        DRIFT_LARGE_SHIFT.set(len(flagged))
    except Exception:
        pass


from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(app):
    load_model()
    yield


app = FastAPI(title="LedgerOps AI Service", version="1.0.0", lifespan=lifespan,
              description="Synthetic-data fraud risk scoring + RAG investigation assistant. Decision support only.")


@app.middleware("http")
async def http_metrics_middleware(request, call_next):
    response = await call_next(request)
    route = request.scope.get("route")
    # Route template (not raw URL) keeps label cardinality bounded.
    path = getattr(route, "path", "other")
    HTTP_REQUESTS.labels(method=request.method, path=path,
                         status=str(response.status_code)).inc()
    return response


class PredictRequest(BaseModel):
    transaction_id: str = "TXN-DEMO-001"
    amount: float = Field(gt=0)
    balance_before: float = Field(default=5000.0, gt=0)
    hour: int = Field(default=14, ge=0, le=23)
    account_age_days: int = Field(default=1000, ge=0)
    device_age_days: int = Field(default=400, ge=0)
    country: str = "CA"
    channel: str = "pos"
    merchant_category: str = "grocery"
    past_median_amount: float | None = None
    txn_count_1h_past: int = 0
    txn_count_24h_past: int = 0
    amount_sum_24h_past: float = 0.0
    hours_since_prev: float = 72.0


class RagRequest(BaseModel):
    question: str


class InvestigateRequest(PredictRequest):
    question: str = "What investigation steps should the analyst take for this flagged transaction?"


def _predict(req: PredictRequest) -> dict:
    feats = features_from_single(
        amount=req.amount, balance_before=req.balance_before, hour=req.hour,
        account_age_days=req.account_age_days, device_age_days=req.device_age_days,
        country=req.country, channel=req.channel, merchant_category=req.merchant_category,
        past_median_amount=req.past_median_amount, txn_count_1h_past=req.txn_count_1h_past,
        txn_count_24h_past=req.txn_count_24h_past, amount_sum_24h_past=req.amount_sum_24h_past,
        hours_since_prev=req.hours_since_prev)
    with LATENCY.time():
        if _state["artifact"] is not None:
            out = predict_one(_state["artifact"], feats)
        else:  # graceful degradation: existing rule thresholds still answer
            score = float(rule_based_score([req.amount])[0])
            out = {"risk_score": score * 100, "fraud_probability": score,
                   "decision_band": "REVIEW" if score >= 0.4 else "LOW_RISK",
                   "model_name": "rule_based_fallback", "model_version": "degraded",
                   "top_contributing_features": [],
                   "explanation": "AI model unavailable; rule-based fallback used. Human review required for flagged items.",
                   "recommended_action": "Send to analyst review queue" if score >= 0.4 else "No action; keep monitoring"}
    PREDICTIONS.labels(band=out["decision_band"]).inc()
    return {"transaction_id": req.transaction_id, "mode": _state["mode"],
            "human_review_required": out["decision_band"] != "LOW_RISK", **out}


@app.get("/health")
def health():
    return {"service": "ai-service", "status": "healthy", "mode": _state["mode"]}


@app.get("/ready")
def ready():
    return {"ready": _state["rag"] is not None, "mode": _state["mode"],
            "model_loaded": _state["artifact"] is not None}


@app.get("/metrics")
def metrics():
    _refresh_drift_gauge()
    return PlainTextResponse(generate_latest(), media_type="text/plain")


@app.get("/model/metadata")
def model_metadata():
    meta = {"mode": _state["mode"], "artifact_path": str(ARTIFACT),
            "data_warning": "Trained on synthetic data; not real-world fraud performance."}
    if _state["artifact"]:
        a = _state["artifact"]
        meta.update({"model_name": a["model_name"], "model_version": a["version"],
                     "threshold": a["threshold"], "features": a["features"],
                     "shap_available": a.get("shap_available", False),
                     "trained_at": a.get("trained_at")})
    if RESULTS.exists():
        res = json.loads(RESULTS.read_text())
        meta["champion_test_metrics"] = res["champion_test_calibrated"]
        meta["model_comparison_test_pr_auc"] = {
            k: v["test"]["pr_auc"] for k, v in res["models"].items()}
    return meta


@app.post("/predict")
def predict(req: PredictRequest):
    return _predict(req)


@app.post("/predict/batch")
def predict_batch(reqs: list[PredictRequest]):
    return {"predictions": [_predict(r) for r in reqs]}


@app.post("/explain")
def explain(req: PredictRequest):
    out = _predict(req)
    return {"transaction_id": req.transaction_id, "explanation": out["explanation"],
            "top_contributing_features": out["top_contributing_features"],
            "model_version": out["model_version"]}


def _rag_query(question: str) -> dict:
    with RAG_LATENCY.time():
        result = _state["rag"].query(question)
    RAG_REQUESTS.labels(
        outcome="refused" if result.get("refused") else "answered").inc()
    return result


@app.post("/rag/query")
def rag_query(req: RagRequest):
    return _rag_query(req.question)


@app.post("/investigate")
def investigate(req: InvestigateRequest):
    prediction = _predict(req)
    rag = _rag_query(req.question)
    return {
        "report_type": "fraud_investigation_case_summary",
        "transaction_id": req.transaction_id,
        "prediction": prediction,
        "policy_guidance": rag["answer"],
        "citations": rag["citations"],
        "recommended_next_steps": [
            "Confirm with the customer through a trusted channel on file.",
            "Review recent transaction velocity and device/country changes.",
            "Record the analyst decision and reason in the case notes.",
        ],
        "human_decision_required": True,
        "note": redact_pii("Synthetic demo data. The model advises; a human analyst decides."),
    }


def _read_json(path: Path):
    try:
        return json.loads(path.read_text()) if path.exists() else None
    except (ValueError, OSError):
        return None


@app.get("/dashboard/summary")
def dashboard_summary():
    """One payload for the dashboard: model comparison (core + DL + tuned),
    drift status, fairness slices, RAG evaluation. All synthetic-data
    results read from the results JSON files the pipelines actually wrote;
    missing files are reported as null, never invented."""
    core = _read_json(RESULTS) or {}
    dl = _read_json(ROOT / "ai/results/deep_learning_results.json") or {}
    adv = _read_json(ROOT / "ai/results/advanced_ml_results.json") or {}
    fairness = _read_json(ROOT / "ai/results/fairness_results.json")
    rag_eval = _read_json(ROOT / "genai/results/rag_evaluation.json")
    drift = _read_json(ROOT / "mlops/drift_report.json") or {}

    comparison = []
    for name, res in (core.get("models") or {}).items():
        comparison.append({"model": name, "source": "core",
                           "test_pr_auc": res["test"]["pr_auc"],
                           "validation_pr_auc": res["validation"]["pr_auc"]})
    for name, res in (dl.get("models") or {}).items():
        comparison.append({"model": name, "source": "deep_learning",
                           "test_pr_auc": res["test"]["pr_auc"],
                           "validation_pr_auc": res["validation"]["pr_auc"]})
    for row in adv.get("champion_challenger_comparison") or []:
        if row["role"] != "serving_champion":
            comparison.append({"model": row["model"], "source": "tuned",
                               "test_pr_auc": row["test_pr_auc"],
                               "validation_pr_auc": row["validation_pr_auc"]})
    comparison.sort(key=lambda r: -r["test_pr_auc"])

    return {
        "data_warning": "Synthetic demo data only; not real-world fraud performance.",
        "mode": _state["mode"],
        "serving_model": (_state["artifact"] or {}).get("model_name"),
        "model_comparison": comparison,
        "challenger_recommendation": adv.get("recommendation"),
        "drift": {
            "unshifted_large_shift_features":
                (drift.get("unshifted_test") or {}).get("large_shift_features_psi_gt_0_25"),
            "simulated_shift_flagged":
                (drift.get("shifted_test") or {}).get("large_shift_features_psi_gt_0_25"),
        },
        "fairness": None if fairness is None else {
            "scope_warning": fairness.get("scope_warning"),
            "overall": fairness.get("overall"),
            "slice_disparities": {
                name: {"flag_rate_ratio_max_min": d.get("flag_rate_ratio_max_min"),
                       "fpr_ratio_max_min": d.get("fpr_ratio_max_min")}
                for name, d in (fairness.get("slices") or {}).items()},
        },
        "rag_evaluation": None if rag_eval is None else {
            k: rag_eval.get(k) for k in
            ("cases", "retrieval_hit_rate_at_4", "refusal_correctness",
             "citation_presence_in_answered", "mean_latency_ms", "provider",
             "retrieval_method_comparison", "prompt_version")},
    }


@app.get("/")
def dashboard():
    return FileResponse(STATIC, media_type="text/html")
