"""Advanced ML: seeded randomized hyperparameter search + champion-challenger.

Run: python -m ai.advanced_ml
Writes ai/results/advanced_ml_results.json and registers the best tuned
model as a *candidate* in mlops/registry.json. It never promotes: promotion
still needs a named human approver (ai/registry.py). Serving champion stays
the gradient-boosting artifact from ai.train until Sai approves a swap.

Method (interview words): try a small random set of settings for each model,
score every try on the validation period with PR-AUC, keep the best settings,
calibrate probabilities on validation, choose the alert threshold on
validation by business cost, and only then look at the test period once.
Tuning on validation can overfit validation a little, so the search is kept
small and the test set stays untouched until final reporting.
"""
from __future__ import annotations

import hashlib
import json
import pickle
import time
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import average_precision_score

from .data import (FEATURES, build_features, dataset_fingerprint,
                   generate_transactions, save_json, time_based_split)
from .modeling import (PlattCalibrator, best_threshold_by_cost,
                       calibration_report, metrics_at)
from .registry import register_model

ROOT = Path(__file__).resolve().parent.parent
CHALLENGER_VERSION = "ledgerops-ai-1.1.0-candidate"


def _sample_params(rng: np.random.Generator, model_name: str) -> dict:
    if model_name == "lightgbm_tuned":
        return {
            "n_estimators": int(rng.choice([200, 300, 450, 600])),
            "learning_rate": float(rng.choice([0.02, 0.03, 0.05, 0.08])),
            "num_leaves": int(rng.choice([15, 31, 63])),
            "min_child_samples": int(rng.choice([10, 20, 40])),
            "subsample": float(rng.choice([0.8, 0.9, 1.0])),
            "colsample_bytree": float(rng.choice([0.8, 0.9, 1.0])),
            "reg_lambda": float(rng.choice([0.0, 1.0, 5.0])),
        }
    if model_name == "gradient_boosting_tuned":
        return {
            "max_iter": int(rng.choice([200, 300, 450])),
            "learning_rate": float(rng.choice([0.03, 0.05, 0.06, 0.09])),
            "max_leaf_nodes": int(rng.choice([15, 31, 63])),
            "min_samples_leaf": int(rng.choice([10, 20, 40])),
            "l2_regularization": float(rng.choice([0.0, 0.1, 1.0])),
        }
    return {  # random_forest_tuned
        "n_estimators": int(rng.choice([300, 500])),
        "max_depth": [None, 8, 12, 16][int(rng.integers(4))],
        "min_samples_leaf": int(rng.choice([1, 2, 5])),
        "max_features": ["sqrt", 0.5, 0.8][int(rng.integers(3))],
    }


def _make_model(model_name: str, params: dict, seed: int, pos_weight: float):
    if model_name == "lightgbm_tuned":
        from lightgbm import LGBMClassifier  # optional dependency
        return LGBMClassifier(**params, scale_pos_weight=pos_weight,
                              random_state=seed, n_jobs=-1, verbose=-1)
    if model_name == "gradient_boosting_tuned":
        return HistGradientBoostingClassifier(**params, random_state=seed)
    return RandomForestClassifier(**params, class_weight="balanced_subsample",
                                  n_jobs=-1, random_state=seed)


# Trial 0 is always the untuned baseline settings, so "tuning helped or not"
# is measured, not assumed.
_BASELINES = {
    "lightgbm_tuned": {"n_estimators": 300, "learning_rate": 0.05,
                       "num_leaves": 31, "min_child_samples": 20,
                       "subsample": 1.0, "colsample_bytree": 1.0,
                       "reg_lambda": 0.0},
    "gradient_boosting_tuned": {"max_iter": 300, "learning_rate": 0.06,
                                "max_leaf_nodes": 31, "min_samples_leaf": 20,
                                "l2_regularization": 0.0},
    "random_forest_tuned": {"n_estimators": 300, "max_depth": None,
                            "min_samples_leaf": 2, "max_features": "sqrt"},
}
N_TRIALS = {"lightgbm_tuned": 17, "gradient_boosting_tuned": 17,
            "random_forest_tuned": 13}  # includes baseline trial 0


def _jsonable(params: dict) -> dict:
    return {k: (None if v is None else float(v) if isinstance(v, float)
                else int(v) if isinstance(v, (int, np.integer)) else v)
            for k, v in params.items()}


def search_one(model_name, train, val, seed=42):
    Xtr, ytr = train[FEATURES], train["is_fraud"].values
    Xv, yv = val[FEATURES], val["is_fraud"].values
    pos_weight = float((ytr == 0).sum() / max((ytr == 1).sum(), 1))
    sample_w = np.where(ytr == 1, pos_weight, 1.0)
    rng = np.random.default_rng(seed)
    trials, best = [], None
    for trial in range(N_TRIALS[model_name]):
        params = _BASELINES[model_name] if trial == 0 else _sample_params(rng, model_name)
        model = _make_model(model_name, params, seed, pos_weight)
        t0 = time.perf_counter()
        if model_name == "gradient_boosting_tuned":
            model.fit(Xtr, ytr, sample_weight=sample_w)
        else:
            model.fit(Xtr, ytr)
        pv = model.predict_proba(Xv)[:, 1]
        score = float(average_precision_score(yv, pv))
        trials.append({"trial": trial, "params": _jsonable(params),
                       "validation_pr_auc": score,
                       "fit_seconds": round(time.perf_counter() - t0, 3)})
        if best is None or score > best["validation_pr_auc"]:
            best = {"model": model, "params": params, "validation_pr_auc": score,
                    "trial": trial}
    trials.sort(key=lambda t: -t["validation_pr_auc"])
    return best, trials


def _shap_global(model, X_sample) -> dict:
    try:
        import shap
        values = shap.TreeExplainer(model).shap_values(X_sample)
        if isinstance(values, list):
            values = values[1]
        elif getattr(values, "ndim", 0) == 3:
            values = values[:, :, 1]
        mean_abs = np.abs(np.asarray(values)).mean(axis=0)
        return {"available": True, "explainer": "TreeExplainer",
                "global_mean_abs_shap": sorted(
                    [{"feature": f, "mean_abs_shap": float(v)}
                     for f, v in zip(FEATURES, mean_abs)],
                    key=lambda r: -r["mean_abs_shap"])}
    except Exception as exc:
        return {"available": False,
                "reason": f"SHAP not executed: {type(exc).__name__}: {exc}"[:300]}


def run(n=12000, seed=42) -> dict:
    raw = generate_transactions(n=n, seed=seed)
    feat = build_features(raw)
    train, val, test = time_based_split(feat)
    Xv, yv = val[FEATURES], val["is_fraud"].values
    Xte, yte = test[FEATURES], test["is_fraud"].values

    models_out, fitted = {}, {}
    for name in N_TRIALS:
        try:
            best, trials = search_one(name, train, val, seed=seed)
        except ImportError as exc:  # e.g. lightgbm missing: honest skip
            models_out[name] = {"available": False, "reason": str(exc)[:200]}
            continue
        model = best["model"]
        calibrator = PlattCalibrator().fit(model.predict_proba(Xv)[:, 1], yv)
        pv_cal = calibrator.predict(model.predict_proba(Xv)[:, 1])
        pte_cal = calibrator.predict(model.predict_proba(Xte)[:, 1])
        thr = best_threshold_by_cost(yv, pv_cal)
        t0 = time.perf_counter(); model.predict_proba(Xte.iloc[:1000])
        models_out[name] = {
            "available": True,
            "best_trial": best["trial"],
            "best_params": _jsonable(best["params"]),
            "baseline_trial_validation_pr_auc": next(
                t["validation_pr_auc"] for t in trials if t["trial"] == 0),
            "best_validation_pr_auc_uncalibrated": best["validation_pr_auc"],
            "n_trials": len(trials),
            "top_trials": trials[:5],
            "validation_calibrated": metrics_at(yv, pv_cal, thr),
            "test_calibrated": metrics_at(yte, pte_cal, thr),
            "test_calibration": calibration_report(yte, pte_cal),
            "inference_ms_per_1000": round((time.perf_counter() - t0) * 1000, 2),
        }
        fitted[name] = (model, calibrator, thr)

    available = [k for k, v in models_out.items() if v.get("available")]
    challenger_name = max(available,
                          key=lambda k: models_out[k]["validation_calibrated"]["pr_auc"])

    # Champion (serving) numbers from the earlier core run, for one table.
    core = json.loads((ROOT / "ai/results/experiment_results.json").read_text())
    comparison = [{
        "role": "serving_champion", "model": core["champion"],
        "validation_pr_auc": core["champion_validation_calibrated"]["pr_auc"],
        "test_pr_auc": core["champion_test_calibrated"]["pr_auc"],
        "test_precision": core["champion_test_calibrated"]["precision"],
        "test_recall": core["champion_test_calibrated"]["recall"],
        "test_f1": core["champion_test_calibrated"]["f1"],
        "test_cost_per_1000_cad": core["champion_test_calibrated"]["business_cost_per_1000_txn"],
    }]
    for name in available:
        m = models_out[name]
        comparison.append({
            "role": "challenger" if name == challenger_name else "tuned_candidate",
            "model": name,
            "validation_pr_auc": m["validation_calibrated"]["pr_auc"],
            "test_pr_auc": m["test_calibrated"]["pr_auc"],
            "test_precision": m["test_calibrated"]["precision"],
            "test_recall": m["test_calibrated"]["recall"],
            "test_f1": m["test_calibrated"]["f1"],
            "test_cost_per_1000_cad": m["test_calibrated"]["business_cost_per_1000_txn"],
        })
    comparison.sort(key=lambda r: -r["validation_pr_auc"])

    model, calibrator, thr = fitted[challenger_name]
    shap_info = _shap_global(model, Xv.head(300))
    perm = permutation_importance(model, Xv, yv, n_repeats=5, random_state=seed,
                                  scoring="average_precision")
    importance = sorted(
        [{"feature": f, "importance": float(i)}
         for f, i in zip(FEATURES, perm.importances_mean)],
        key=lambda r: -r["importance"])

    champ_val = comparison[[r["role"] for r in comparison].index("serving_champion")]["validation_pr_auc"]
    chall_val = models_out[challenger_name]["validation_calibrated"]["pr_auc"]
    recommendation = (
        f"Recommend promoting {challenger_name} after human review: validation "
        f"PR-AUC {chall_val:.3f} vs serving champion {champ_val:.3f}. "
        "NOT auto-promoted; Sai (named approver) must approve, and serving "
        "needs the optional LightGBM dependency if the challenger is LightGBM."
        if chall_val > champ_val else
        f"Keep serving champion: challenger {challenger_name} validation PR-AUC "
        f"{chall_val:.3f} does not beat champion {champ_val:.3f}. No promotion.")

    # Save challenger artifact (gitignored) in the same shape ai-service loads,
    # so an approved promotion is a file swap, not a rewrite.
    artifact = {"model": model, "model_name": challenger_name,
                "calibrator": calibrator, "threshold": thr, "features": FEATURES,
                "version": CHALLENGER_VERSION,
                "feature_medians": {f: float(train[f].median()) for f in FEATURES},
                "importance": importance,
                "shap_available": shap_info.get("available", False),
                "seed": seed}
    art_path = ROOT / "ai/artifacts/challenger_model.pkl"
    art_path.parent.mkdir(parents=True, exist_ok=True)
    with open(art_path, "wb") as fh:
        pickle.dump(artifact, fh)
    digest = hashlib.sha256(art_path.read_bytes()).hexdigest()
    art_path.with_suffix(art_path.suffix + ".sha256").write_text(digest + "\n")

    entry = register_model(
        version=CHALLENGER_VERSION, model_name=challenger_name,
        metrics=models_out[challenger_name]["test_calibrated"],
        dataset_fingerprint=dataset_fingerprint(raw), seed=seed,
        artifact_path="ai/artifacts/challenger_model.pkl",
        extra={"role": "challenger", "recommendation": recommendation,
               "best_params": models_out[challenger_name]["best_params"],
               "shap_available": shap_info.get("available", False)})

    summary = {
        "dataset": {"kind": "synthetic", "n": n, "seed": seed,
                    "fingerprint": dataset_fingerprint(raw),
                    "warning": "Synthetic teaching data; not real-world performance."},
        "method": "Seeded randomized search scored on validation PR-AUC; "
                  "Platt calibration + cost threshold on validation; test once.",
        "models": models_out,
        "champion_challenger_comparison": comparison,
        "challenger": challenger_name,
        "challenger_shap": shap_info,
        "challenger_permutation_importance_validation": importance,
        "recommendation": recommendation,
        "registry_entry": entry,
        "auto_promoted": False,
    }
    save_json(summary, ROOT / "ai/results/advanced_ml_results.json")
    print(json.dumps({"challenger": challenger_name,
                      "comparison": comparison,
                      "shap_available": shap_info.get("available"),
                      "recommendation": recommendation}, indent=2))
    return summary


if __name__ == "__main__":
    run()
