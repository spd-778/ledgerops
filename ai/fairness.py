"""Fairness / slice analysis on synthetic segments.

Run: python -m ai.fairness  -> ai/results/fairness_results.json

Honest scope: the synthetic generator has NO protected attributes (no age,
gender, ethnicity, income...). So this is NOT a protected-group fairness
audit and must never be quoted as one. What it does check is whether the
serving champion's errors concentrate in operational slices a bank would
monitor anyway: domestic vs foreign, channel, merchant risk tier, account
age band, new vs established device, amount band. Several of these are
model features, so different flag rates are expected; the question is
whether false-positive / false-negative rates blow up for one slice.
Groups with few fraud cases give noisy rates and are flagged as such.
"""
from __future__ import annotations

import hashlib
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from .data import (FEATURES, MERCHANT_RISK, build_features,
                   generate_transactions, save_json, time_based_split)

ROOT = Path(__file__).resolve().parent.parent


def _load_champion():
    path = ROOT / "ai/artifacts/model.pkl"
    sidecar = path.with_suffix(path.suffix + ".sha256")
    if not path.exists() or not sidecar.exists():
        raise FileNotFoundError("champion artifact missing; run python -m ai.train")
    if hashlib.sha256(path.read_bytes()).hexdigest() != sidecar.read_text().strip():
        raise ValueError("champion artifact hash mismatch; refusing to load")
    with open(path, "rb") as fh:
        return pickle.load(fh)  # nosec B301 hash-verified self-trained artifact


def slice_labels(raw: pd.DataFrame) -> pd.DataFrame:
    """Operational slices from raw columns (not protected attributes)."""
    out = pd.DataFrame(index=raw.index)
    out["geography"] = np.where(raw["country"] == "CA", "domestic_CA", "foreign")
    out["channel"] = raw["channel"]
    risk = raw["merchant_category"].map(MERCHANT_RISK)
    out["merchant_risk_tier"] = pd.cut(
        risk, [-0.01, 0.15, 0.45, 1.0], labels=["low", "medium", "high"]).astype(str)
    out["account_age_band"] = pd.cut(
        raw["account_age_days"], [-1, 365, 1095, 10**9],
        labels=["<1y", "1-3y", ">3y"]).astype(str)
    out["device"] = np.where(raw["device_age_days"] <= 2, "new_device", "established_device")
    out["amount_band"] = pd.cut(
        raw["amount"], [0, 100, 500, 2000, 10**9],
        labels=["<=100", "100-500", "500-2000", ">2000"]).astype(str)
    return out


def group_metrics(y: np.ndarray, pred: np.ndarray) -> dict:
    tp = int(((pred == 1) & (y == 1)).sum()); fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    return {
        "n": int(len(y)), "fraud_n": int(y.sum()),
        "fraud_rate": float(y.mean()) if len(y) else None,
        "flag_rate": float(pred.mean()) if len(y) else None,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall_tpr": tp / (tp + fn) if tp + fn else None,
        "false_positive_rate": fp / (fp + tn) if fp + tn else None,
        "false_negative_rate": fn / (fn + tp) if fn + tp else None,
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "small_sample_warning": bool(y.sum() < 5),
    }


def fairness_report(y, proba, threshold, slices: pd.DataFrame) -> dict:
    pred = (np.asarray(proba) >= threshold).astype(int)
    y = np.asarray(y)
    report = {"overall": group_metrics(y, pred), "slices": {}}
    for col in slices.columns:
        groups = {}
        for value, idx in slices.groupby(col).groups.items():
            pos = slices.index.get_indexer(idx)
            groups[str(value)] = group_metrics(y[pos], pred[pos])
        # Disparity = worst/best ratio among groups with enough data.
        def ratio(key, min_fraud=0):
            vals = [g[key] for g in groups.values()
                    if g[key] is not None and g["fraud_n"] >= min_fraud and g["n"] >= 50]
            if len(vals) < 2 or min(vals) == 0:
                return None
            return float(max(vals) / min(vals))
        report["slices"][col] = {
            "groups": groups,
            "flag_rate_ratio_max_min": ratio("flag_rate"),
            "fpr_ratio_max_min": ratio("false_positive_rate"),
            "recall_ratio_max_min_reliable_groups": ratio("recall_tpr", min_fraud=5),
        }
    return report


def run(n=12000, seed=42) -> dict:
    raw = generate_transactions(n=n, seed=seed)
    feat = build_features(raw)
    _, _, test = time_based_split(feat)
    raw_test = raw.set_index("transaction_id").loc[test["transaction_id"]].reset_index()
    artifact = _load_champion()
    raw_proba = artifact["model"].predict_proba(test[FEATURES])[:, 1]
    proba = artifact["calibrator"].predict(raw_proba)
    report = fairness_report(test["is_fraud"].values, proba,
                             artifact["threshold"], slice_labels(raw_test))
    summary = {
        "model": artifact["model_name"], "model_version": artifact["version"],
        "threshold": artifact["threshold"], "split": "test (unseen, synthetic)",
        "scope_warning": "Operational slices only. No protected attributes exist "
                         "in the synthetic data, so this is not a protected-group "
                         "fairness audit. Several slices are model features, so "
                         "flag-rate differences are expected by design.",
        **report,
    }
    save_json(summary, ROOT / "ai/results/fairness_results.json")
    for col, data in report["slices"].items():
        print(col, {g: (round(m["flag_rate"], 3), m["fraud_n"])
                    for g, m in data["groups"].items()},
              "fpr_ratio=", data["fpr_ratio_max_min"])
    return summary


if __name__ == "__main__":
    run()
