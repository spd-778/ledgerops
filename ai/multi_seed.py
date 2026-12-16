"""Multi-seed validation: is the champion's lead stable, or one lucky seed?

Run: python -m ai.multi_seed [--seeds 42 7 123 2024 99] [--n 12000]
Writes ai/results/multi_seed_results.json.

Method (same pipeline every seed): generate synthetic transactions with a
different generator seed, build leakage-safe features, time-based
70/15/15 split, train each model on train, Platt-calibrate and choose the
alert threshold by business cost on validation, report test metrics once.
Model settings are FIXED across seeds (champion settings from ai.modeling;
challenger/LightGBM settings are the best params found by the seed-42
hyperparameter search in ai/results/advanced_ml_results.json) — we do not
re-tune per seed, because the question is stability of the chosen models,
not a new search. Note seed 42 is therefore the tuning seed; the other
seeds are the honest stability check.

Synthetic-data limit: different seeds still come from the same generator,
so this measures sampling noise, not real-world generalisation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import (FEATURES, build_features, dataset_fingerprint,
                   generate_transactions, save_json, time_based_split)
from .modeling import PlattCalibrator, best_threshold_by_cost, metrics_at

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SEEDS = [42, 7, 123, 2024, 99]


def _tuned_params(model_name: str, fallback: dict) -> dict:
    path = ROOT / "ai/results/advanced_ml_results.json"
    try:
        data = json.loads(path.read_text())
        return data["models"][model_name]["best_params"]
    except Exception:
        return fallback


def _make_models(seed: int, pos_weight: float) -> dict:
    """Fixed settings per model; only the data seed changes."""
    challenger_params = _tuned_params("gradient_boosting_tuned", {
        "max_iter": 300, "learning_rate": 0.03, "max_leaf_nodes": 15,
        "min_samples_leaf": 20, "l2_regularization": 1.0})
    lightgbm_params = _tuned_params("lightgbm_tuned", {
        "n_estimators": 600, "learning_rate": 0.03, "num_leaves": 15,
        "min_child_samples": 40, "subsample": 0.9, "colsample_bytree": 0.8,
        "reg_lambda": 1.0})
    models = {
        # Serving champion settings (ai/modeling.py _models).
        "gradient_boosting_champion": HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.06, max_leaf_nodes=31,
            random_state=seed),
        "gradient_boosting_tuned_challenger": HistGradientBoostingClassifier(
            **challenger_params, random_state=seed),
        "logistic_regression": make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=1000, class_weight="balanced",
                               random_state=seed)),
    }
    try:
        from lightgbm import LGBMClassifier
        models["lightgbm_tuned"] = LGBMClassifier(
            **lightgbm_params, scale_pos_weight=pos_weight,
            random_state=seed, n_jobs=-1, verbose=-1)
    except ImportError:
        models["lightgbm_tuned"] = None  # recorded as unavailable, not faked
    return models


def run_seed(seed: int, n: int = 12000) -> dict:
    raw = generate_transactions(n=n, seed=seed)
    feat = build_features(raw)
    train, val, test = time_based_split(feat)
    Xtr, ytr = train[FEATURES], train["is_fraud"].values
    Xv, yv = val[FEATURES], val["is_fraud"].values
    Xte, yte = test[FEATURES], test["is_fraud"].values
    pos_weight = float((ytr == 0).sum() / max((ytr == 1).sum(), 1))
    sample_w = np.where(ytr == 1, pos_weight, 1.0)

    out = {"seed": seed, "dataset_fingerprint": dataset_fingerprint(raw),
           "fraud_rates": {"train": float(ytr.mean()),
                           "validation": float(yv.mean()),
                           "test": float(yte.mean())},
           "test_fraud_count": int(yte.sum()), "models": {}}
    for name, model in _make_models(seed, pos_weight).items():
        if model is None:
            out["models"][name] = {"available": False,
                                   "reason": "lightgbm not installed"}
            continue
        if name.startswith("gradient_boosting"):
            model.fit(Xtr, ytr, sample_weight=sample_w)
        else:
            model.fit(Xtr, ytr)
        calibrator = PlattCalibrator().fit(model.predict_proba(Xv)[:, 1], yv)
        pv = calibrator.predict(model.predict_proba(Xv)[:, 1])
        pte = calibrator.predict(model.predict_proba(Xte)[:, 1])
        thr = best_threshold_by_cost(yv, pv)
        out["models"][name] = {
            "available": True,
            "validation": metrics_at(yv, pv, thr),
            "test": metrics_at(yte, pte, thr),
        }
    return out


def summarise(per_seed: list[dict]) -> dict:
    summary = {}
    names = per_seed[0]["models"].keys()
    for name in names:
        rows = [s["models"][name] for s in per_seed
                if s["models"][name].get("available")]
        if not rows:
            summary[name] = {"available": False, "seeds_completed": 0}
            continue
        entry = {"available": True, "seeds_completed": len(rows)}
        for split in ("validation", "test"):
            entry[split] = {}
            for metric in ("pr_auc", "roc_auc", "precision", "recall", "f1"):
                vals = np.array([r[split][metric] for r in rows], dtype=float)
                entry[split][metric] = {
                    "mean": float(vals.mean()),
                    # sample std (ddof=1): spread across seeds, not population
                    "std": float(vals.std(ddof=1)) if len(vals) > 1 else 0.0,
                    "min": float(vals.min()), "max": float(vals.max()),
                    "per_seed": [float(v) for v in vals],
                }
        summary[name] = entry
    return summary


def run(seeds=None, n: int = 12000) -> dict:
    seeds = list(seeds or DEFAULT_SEEDS)
    per_seed = []
    for seed in seeds:
        result = run_seed(seed, n=n)
        per_seed.append(result)
        print(f"seed {seed}: " + ", ".join(
            f"{name} test PR-AUC {m['test']['pr_auc']:.3f}"
            for name, m in result["models"].items() if m.get("available")))
    summary = summarise(per_seed)
    report = {
        "kind": "multi_seed_validation",
        "dataset": {"kind": "synthetic", "n_per_seed": n, "seeds": seeds,
                    "warning": "Same generator, different seeds: measures "
                               "sampling noise, not real-world performance. "
                               "Seed 42 was the hyperparameter-tuning seed."},
        "method": "Fixed model settings; per seed: leakage-safe features, "
                  "time-based 70/15/15 split, Platt calibration + cost "
                  "threshold on validation, test reported once. "
                  "Mean +/- sample std (ddof=1) across seeds.",
        "summary": summary,
        "per_seed": per_seed,
    }
    save_json(report, ROOT / "ai/results/multi_seed_results.json")
    for name, entry in summary.items():
        if entry.get("available"):
            t = entry["test"]
            print(f"{name}: test PR-AUC {t['pr_auc']['mean']:.3f}±"
                  f"{t['pr_auc']['std']:.3f} precision "
                  f"{t['precision']['mean']:.3f}±{t['precision']['std']:.3f} "
                  f"recall {t['recall']['mean']:.3f}±{t['recall']['std']:.3f}")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", default=DEFAULT_SEEDS)
    parser.add_argument("--n", type=int, default=12000)
    args = parser.parse_args()
    run(seeds=args.seeds, n=args.n)
