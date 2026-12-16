"""Train LedgerOps AI core: python -m ai.train [--mlflow] [--n 12000]

Writes: ai/results/{eda,experiment_results}.json, sample CSV,
mlops/registry.json, and the model artifact to ai/artifacts/ (gitignored).
MLflow logging runs only with --mlflow (or LEDGEROPS_MLFLOW=1) and a local
local SQLite store; it is never required for the demo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pickle
from pathlib import Path

from .data import (build_features, dataset_fingerprint, eda_summary,
                   generate_transactions, save_json, time_based_split,
                   validate_transactions)
from .modeling import MODEL_VERSION, train_and_compare
from .registry import register_model

ROOT = Path(__file__).resolve().parent.parent


def run(n=12000, seed=42, use_mlflow=False, artifact_path=None) -> dict:
    raw = generate_transactions(n=n, seed=seed)
    quality = validate_transactions(raw)
    feat = build_features(raw)
    train, val, test = time_based_split(feat)
    eda = eda_summary(raw, feat)
    eda["data_quality"] = quality
    save_json(eda, ROOT / "ai/results/eda.json")
    (ROOT / "ai/data").mkdir(parents=True, exist_ok=True)
    raw.head(20).to_csv(ROOT / "ai/data/sample_transactions.csv", index=False)
    out = train_and_compare(train, val, test, seed=seed)
    summary = out["summary"]
    summary["dataset"] = {"kind": "synthetic", "n": n, "seed": seed,
                          "fingerprint": dataset_fingerprint(raw),
                          "warning": "Synthetic teaching data; metrics are not real-world fraud performance."}
    save_json(summary, ROOT / "ai/results/experiment_results.json")
    artifact_path = Path(artifact_path or ROOT / "ai/artifacts/model.pkl")
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    with open(artifact_path, "wb") as fh:
        pickle.dump(out["artifact"], fh)
    # Integrity sidecar: ai-service verifies this hash before unpickling,
    # so a tampered/replaced artifact is refused instead of executed.
    digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
    artifact_path.with_suffix(artifact_path.suffix + ".sha256").write_text(digest + "\n")
    entry = register_model(
        version=MODEL_VERSION, model_name=summary["champion"],
        metrics=summary["champion_test_calibrated"],
        dataset_fingerprint=summary["dataset"]["fingerprint"], seed=seed,
        artifact_path=str(artifact_path.relative_to(ROOT)) if artifact_path.is_relative_to(ROOT) else str(artifact_path))
    summary["registry_entry"] = entry
    if use_mlflow or os.environ.get("LEDGEROPS_MLFLOW") == "1":
        summary["mlflow"] = log_to_mlflow(summary)
        save_json(summary, ROOT / "ai/results/experiment_results.json")
    print(json.dumps({"champion": summary["champion"],
                      "test": summary["champion_test_calibrated"],
                      "shap_available": summary["shap"].get("available"),
                      "artifact": str(artifact_path)}, indent=2))
    return summary


def log_to_mlflow(summary: dict) -> dict:
    import mlflow  # optional dependency, imported only when requested
    (ROOT / "mlops").mkdir(exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{ROOT / 'mlops/mlflow.db'}")
    mlflow.set_experiment("ledgerops-ai")
    with mlflow.start_run(run_name=summary["champion"]):
        mlflow.log_param("champion", summary["champion"])
        mlflow.log_param("seed", summary["dataset"]["seed"])
        mlflow.log_param("dataset_fingerprint", summary["dataset"]["fingerprint"])
        for k, v in summary["champion_test_calibrated"].items():
            if isinstance(v, (int, float)):
                mlflow.log_metric(f"test_{k}", float(v))
        for name, res in summary["models"].items():
            mlflow.log_metric(f"{name}_validation_pr_auc", res["validation"]["pr_auc"])
        run_id = mlflow.active_run().info.run_id
    return {"executed": True, "run_id": run_id, "tracking_uri": "sqlite:///mlops/mlflow.db (local, gitignored)",
            "note": "Local file store, gitignored. No paid tracking server."}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=12000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--mlflow", action="store_true")
    args = ap.parse_args()
    run(n=args.n, seed=args.seed, use_mlflow=args.mlflow)
