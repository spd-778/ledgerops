"""Local JSON model registry + promotion gate.

Retraining creates a *candidate*. Promotion to champion requires a named
human approver; nothing auto-promotes. MLflow (ai.train --mlflow) is the
experiment tracker; this file is the small, reviewable registry record.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "mlops/registry.json"


def _load(path=REGISTRY_PATH) -> dict:
    if Path(path).exists():
        return json.loads(Path(path).read_text())
    return {"models": [], "champion_version": None}


def register_model(version, model_name, metrics, dataset_fingerprint, seed,
                   artifact_path, path=REGISTRY_PATH, extra=None) -> dict:
    reg = _load(path)
    entry = {"version": version, "model_name": model_name, "status": "candidate",
             "metrics_test": metrics, "dataset_fingerprint": dataset_fingerprint,
             "seed": seed, "artifact_path": artifact_path,
             "registered_at": datetime.now(timezone.utc).isoformat(),
             "promotion_requires": "named human approver + validation review"}
    if extra:
        entry.update(extra)
    reg["models"] = [m for m in reg["models"] if m["version"] != version] + [entry]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(reg, indent=2) + "\n")
    return entry


def promote_model(version: str, approved_by: str, path=REGISTRY_PATH) -> dict:
    if not approved_by or not approved_by.strip():
        raise ValueError("promotion requires a named human approver")
    reg = _load(path)
    for m in reg["models"]:
        if m["version"] == version:
            m["status"] = "champion"; m["approved_by"] = approved_by
            m["promoted_at"] = datetime.now(timezone.utc).isoformat()
            reg["champion_version"] = version
            Path(path).write_text(json.dumps(reg, indent=2) + "\n")
            return m
    raise KeyError(f"model version not registered: {version}")
