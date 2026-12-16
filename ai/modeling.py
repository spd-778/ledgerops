"""Model comparison: rule baseline vs ML, honest evaluation, explanations.

Champion is chosen on VALIDATION PR-AUC (fraud is rare, so precision-recall
matters more than accuracy). Threshold is chosen on validation by business
cost. Test data is touched once, for final reporting.
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import (HistGradientBoostingClassifier,
                              IsolationForest, RandomForestClassifier)
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, balanced_accuracy_score,
                             brier_score_loss, confusion_matrix,
                             precision_recall_fscore_support, roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from .data import FEATURES

# Business-cost assumptions (stated, not hidden): reviewing/annoying a good
# customer costs CAD 25; missing one fraud costs CAD 500 on average.
COST_FP, COST_FN = 25.0, 500.0
MODEL_VERSION = "ledgerops-ai-1.0.0"


def rule_based_score(amounts) -> np.ndarray:
    """Exact replica of services/fraud-service thresholds, as a 0-1 score."""
    a = np.asarray(amounts, dtype=float)
    return np.select([a >= 10000, a >= 5000, a >= 2000], [1.0, 0.70, 0.40], default=0.0)


def _models(seed=42):
    return {
        "logistic_regression": make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=1000, class_weight="balanced", random_state=seed)),
        "decision_tree": DecisionTreeClassifier(
            max_depth=6, min_samples_leaf=20, class_weight="balanced", random_state=seed),
        "random_forest": RandomForestClassifier(
            n_estimators=300, min_samples_leaf=2, class_weight="balanced_subsample",
            n_jobs=-1, random_state=seed),
        "gradient_boosting": HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.06, max_leaf_nodes=31, random_state=seed),
        "svm_rbf": make_pipeline(
            StandardScaler(),
            SVC(C=1.0, gamma="scale", class_weight="balanced", probability=True, random_state=seed)),
    }


def metrics_at(y_true, proba, threshold) -> dict:
    pred = (proba >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, pred, labels=[0, 1]).ravel()
    prec, rec, f1, _ = precision_recall_fscore_support(
        y_true, pred, average="binary", zero_division=0)
    return {
        "threshold": float(threshold), "accuracy": float((tp + tn) / max(tp + tn + fp + fn, 1)),
        "precision": float(prec), "recall": float(rec), "f1": float(f1),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, pred)),
        "roc_auc": float(roc_auc_score(y_true, proba)) if len(set(y_true)) > 1 else None,
        "pr_auc": float(average_precision_score(y_true, proba)),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "false_positive_rate": float(fp / max(fp + tn, 1)),
        "false_negative_rate": float(fn / max(fn + tp, 1)),
        "business_cost_total": float(fp * COST_FP + fn * COST_FN),
        "business_cost_per_1000_txn": float((fp * COST_FP + fn * COST_FN) / len(y_true) * 1000),
    }


def best_threshold_by_cost(y_true, proba) -> float:
    best_t, best_c = 0.5, float("inf")
    for t in np.linspace(0.02, 0.95, 94):
        pred = proba >= t
        fp = int(((pred == 1) & (y_true == 0)).sum()); fn = int(((pred == 0) & (y_true == 1)).sum())
        cost = fp * COST_FP + fn * COST_FN
        if cost < best_c:
            best_c, best_t = cost, float(t)
    return best_t


def calibration_report(y_true, proba, bins=10) -> dict:
    edges = np.linspace(0, 1, bins + 1); rows, ece = [], 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (proba >= lo) & (proba < hi if hi < 1 else proba <= hi)
        if m.sum():
            rows.append({"bin": [round(float(lo), 2), round(float(hi), 2)], "n": int(m.sum()),
                         "mean_predicted": float(proba[m].mean()),
                         "observed_rate": float(np.asarray(y_true)[m].mean())})
            ece += abs(proba[m].mean() - np.asarray(y_true)[m].mean()) * m.mean()
    return {"brier_score": float(brier_score_loss(y_true, proba)),
            "expected_calibration_error": float(ece), "bins": rows}


class PlattCalibrator:
    """Sigmoid (Platt) calibration fitted on validation scores only."""
    def fit(self, proba, y):
        eps = 1e-6; logit = np.log(np.clip(proba, eps, 1 - eps) / (1 - np.clip(proba, eps, 1 - eps)))
        self.lr_ = LogisticRegression(max_iter=1000).fit(logit.reshape(-1, 1), y)
        return self
    def predict(self, proba):
        eps = 1e-6; p = np.clip(proba, eps, 1 - eps)
        logit = np.log(p / (1 - p))
        return self.lr_.predict_proba(logit.reshape(-1, 1))[:, 1]


def train_and_compare(train, val, test, seed=42) -> dict:
    Xtr, ytr = train[FEATURES], train["is_fraud"].values
    Xv, yv = val[FEATURES], val["is_fraud"].values
    Xte, yte = test[FEATURES], test["is_fraud"].values
    results, fitted = {}, {}
    # rule baseline: score from amount only; threshold 0.40 = REVIEW or worse
    for name, split, y in [("validation", val, yv), ("test", test, yte)]:
        pass
    results["rule_based_baseline"] = {
        "validation": metrics_at(yv, rule_based_score(val["amount"]), 0.40),
        "test": metrics_at(yte, rule_based_score(test["amount"]), 0.40),
        "note": "Existing fraud-service thresholds; flagged = REVIEW or REJECTED (>= CAD 2000).",
    }
    sample_w = np.where(ytr == 1, (ytr == 0).sum() / max((ytr == 1).sum(), 1), 1.0)
    for name, model in _models(seed).items():
        t0 = time.perf_counter()
        if name == "gradient_boosting":
            model.fit(Xtr, ytr, sample_weight=sample_w)
        else:
            model.fit(Xtr, ytr)
        train_s = time.perf_counter() - t0
        pv = model.predict_proba(Xv)[:, 1]; pte = model.predict_proba(Xte)[:, 1]
        thr = best_threshold_by_cost(yv, pv)
        t0 = time.perf_counter(); model.predict_proba(Xte.iloc[:1000]); lat = time.perf_counter() - t0
        results[name] = {
            "validation": metrics_at(yv, pv, thr), "test": metrics_at(yte, pte, thr),
            "threshold_chosen_on": "validation (min business cost)",
            "train_seconds": round(train_s, 3),
            "inference_ms_per_1000": round(lat * 1000, 2),
        }
        fitted[name] = model
    champion_name = max(fitted, key=lambda n: results[n]["validation"]["pr_auc"])
    champ = fitted[champion_name]
    calibrator = PlattCalibrator().fit(champ.predict_proba(Xv)[:, 1], yv)
    pv_cal = calibrator.predict(champ.predict_proba(Xv)[:, 1])
    pte_cal = calibrator.predict(champ.predict_proba(Xte)[:, 1])
    thr_cal = best_threshold_by_cost(yv, pv_cal)
    # permutation importance on validation (model-agnostic, honest fallback)
    perm = permutation_importance(champ, Xv, yv, n_repeats=5, random_state=seed,
                                  scoring="average_precision")
    importance = sorted(
        [{"feature": f, "importance": float(i)} for f, i in zip(FEATURES, perm.importances_mean)],
        key=lambda r: -r["importance"])
    # secondary experiments
    iso = IsolationForest(n_estimators=200, contamination=float(ytr.mean()), random_state=seed)
    iso.fit(Xtr[ytr == 0])
    iso_score = -iso.score_samples(Xte)
    acct = pd.concat([train, val, test]).groupby("account_id").agg(
        txn_count=("amount", "size"), mean_amount=("amount", "mean"),
        max_amount=("amount", "max"), fraud_rate=("is_fraud", "mean")).reset_index()
    km_feats = StandardScaler().fit_transform(np.log1p(acct[["txn_count", "mean_amount", "max_amount"]]))
    km = KMeans(n_clusters=4, n_init=10, random_state=seed).fit(km_feats)
    acct["segment"] = km.labels_
    segments = acct.groupby("segment").agg(
        accounts=("account_id", "size"), mean_txn_count=("txn_count", "mean"),
        mean_amount=("mean_amount", "mean"), fraud_rate=("fraud_rate", "mean")).round(4)
    shap_info = try_shap(champ, champion_name, Xv.head(300))
    summary = {
        "champion": champion_name,
        "champion_selection": "Highest validation PR-AUC; accuracy not used (rare fraud).",
        "champion_threshold_calibrated": thr_cal,
        "champion_validation_calibrated": metrics_at(yv, pv_cal, thr_cal),
        "champion_test_calibrated": metrics_at(yte, pte_cal, thr_cal),
        "champion_test_calibration": calibration_report(yte, pte_cal),
        "models": results,
        "permutation_importance_validation": importance,
        "isolation_forest_test": {
            "roc_auc": float(roc_auc_score(yte, iso_score)),
            "pr_auc": float(average_precision_score(yte, iso_score)),
            "note": "Unsupervised anomaly score, trained on legitimate train rows only."},
        "kmeans_account_segments": segments.reset_index().to_dict("records"),
        "shap": shap_info,
        "cost_assumptions": {"false_positive_cad": COST_FP, "false_negative_cad": COST_FN},
        "split_sizes": {"train": int(len(train)), "validation": int(len(val)), "test": int(len(test))},
        "fraud_rates": {"train": float(ytr.mean()), "validation": float(yv.mean()), "test": float(yte.mean())},
    }
    artifact = {"model": champ, "model_name": champion_name, "calibrator": calibrator,
                "threshold": thr_cal, "features": FEATURES, "version": MODEL_VERSION,
                "feature_medians": {f: float(train[f].median()) for f in FEATURES},
                "importance": importance, "shap_available": shap_info.get("available", False),
                "trained_at": datetime.now(timezone.utc).isoformat(), "seed": seed}
    return {"summary": summary, "artifact": artifact}


def try_shap(model, model_name, X_sample) -> dict:
    """Use SHAP only if it really imports and runs. Never fake it."""
    try:
        import shap  # noqa
        base = model.steps[-1][1] if hasattr(model, "steps") else model
        if model_name in ("random_forest", "decision_tree", "gradient_boosting"):
            explainer = shap.TreeExplainer(base)
            values = explainer.shap_values(X_sample)
            if isinstance(values, list):
                values = values[1]
            elif getattr(values, "ndim", 0) == 3:
                values = values[:, :, 1]
        elif model_name == "logistic_regression":
            scaler = model.steps[0][1]
            explainer = shap.LinearExplainer(base, scaler.transform(X_sample))
            values = explainer.shap_values(scaler.transform(X_sample))
        else:
            return {"available": False, "reason": f"No SHAP explainer wired for {model_name}; permutation importance used."}
        mean_abs = np.abs(np.asarray(values)).mean(axis=0)
        return {"available": True, "explainer": type(explainer).__name__,
                "global_mean_abs_shap": sorted(
                    [{"feature": f, "mean_abs_shap": float(v)} for f, v in zip(FEATURES, mean_abs)],
                    key=lambda r: -r["mean_abs_shap"])}
    except Exception as exc:  # import or runtime failure -> honest fallback
        return {"available": False, "reason": f"SHAP not executed: {type(exc).__name__}: {exc}"[:300]}


_EXPLAINER_CACHE: dict = {}


def _tree_explainer(base):
    """Cache the SHAP explainer per model object. Building it per request
    dominated /predict latency in the local load test."""
    key = id(base)
    if key not in _EXPLAINER_CACHE:
        import shap
        _EXPLAINER_CACHE.clear()
        _EXPLAINER_CACHE[key] = shap.TreeExplainer(base)
    return _EXPLAINER_CACHE[key]


def explain_prediction(artifact, feature_dict: dict, top_k=5) -> list[dict]:
    """Local explanation. SHAP if available for champion, else a clearly
    labelled contribution heuristic: deviation from train median x global
    permutation importance, signed by whether the value is above median."""
    x = pd.DataFrame([{f: feature_dict[f] for f in FEATURES}], columns=FEATURES)
    model, name = artifact["model"], artifact["model_name"]
    if artifact.get("shap_available"):
        try:
            import shap
            base = model.steps[-1][1] if hasattr(model, "steps") else model
            if name in ("random_forest", "decision_tree", "gradient_boosting",
                        "gradient_boosting_tuned", "lightgbm_tuned",
                        "random_forest_tuned"):
                values = _tree_explainer(base).shap_values(x)
                if isinstance(values, list):
                    values = values[1]
                elif getattr(values, "ndim", 0) == 3:
                    values = values[:, :, 1]
                vals = np.asarray(values).ravel()
            else:
                scaler = model.steps[0][1]
                vals = np.asarray(shap.LinearExplainer(
                    base, scaler.transform(x)).shap_values(scaler.transform(x))).ravel()
            rows = [{"feature": f, "value": float(feature_dict[f]),
                     "contribution": float(v), "method": "shap"}
                    for f, v in zip(FEATURES, vals)]
            return sorted(rows, key=lambda r: -abs(r["contribution"]))[:top_k]
        except Exception:
            pass  # fall through to labelled heuristic
    imp = {r["feature"]: r["importance"] for r in artifact["importance"]}
    rows = []
    for f in FEATURES:
        med = artifact["feature_medians"][f]
        scale = abs(med) + 1.0
        deviation = (feature_dict[f] - med) / scale
        rows.append({"feature": f, "value": float(feature_dict[f]),
                     "contribution": float(deviation * max(imp.get(f, 0), 0)),
                     "method": "permutation_importance_x_deviation (heuristic, not SHAP)"})
    return sorted(rows, key=lambda r: -abs(r["contribution"]))[:top_k]


def predict_one(artifact, feature_dict: dict) -> dict:
    x = pd.DataFrame([{f: feature_dict[f] for f in FEATURES}], columns=FEATURES)
    raw = float(artifact["model"].predict_proba(x)[0, 1])
    proba = float(artifact["calibrator"].predict(np.array([raw]))[0])
    thr = artifact["threshold"]
    band = "HIGH_RISK_REVIEW" if proba >= max(thr, 0.5) else (
        "REVIEW" if proba >= thr else "LOW_RISK")
    top = explain_prediction(artifact, feature_dict)
    drivers = ", ".join(r["feature"].replace("_", " ") for r in top[:3]
                        if r["contribution"] > 0) or "no strong risk drivers"
    return {
        "risk_score": round(proba * 100, 2), "fraud_probability": round(proba, 6),
        "decision_band": band, "threshold": thr,
        "model_name": artifact["model_name"], "model_version": artifact["version"],
        "top_contributing_features": top,
        "explanation": (f"Estimated fraud probability {proba:.1%}. Main factors: {drivers}. "
                        "This score supports a human analyst; it does not approve or "
                        "reject a real transaction by itself."),
        "recommended_action": ("Send to analyst review queue" if band != "LOW_RISK"
                               else "No action; keep monitoring"),
        "audit_id": f"AUD-{uuid.uuid4().hex[:12].upper()}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
