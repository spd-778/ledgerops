"""Drift check: Population Stability Index (PSI) + KS test per feature.

Run: python -m ai.drift   (compares train period vs a deliberately shifted
sample, so the report shows what drift detection looks like when it fires)
PSI < 0.1 stable, 0.1-0.25 moderate, > 0.25 large shift (rule of thumb).
"""
from __future__ import annotations

import numpy as np
from scipy import stats

from .data import FEATURES, build_features, generate_transactions, save_json, time_based_split


def psi(expected, actual, bins=10) -> float:
    edges = np.quantile(expected, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(expected, edges)[0] / len(expected)
    a = np.histogram(actual, edges)[0] / len(actual)
    e, a = np.clip(e, 1e-4, None), np.clip(a, 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def drift_report(reference, current) -> dict:
    rows = {}
    for f in FEATURES:
        ks = stats.ks_2samp(reference[f], current[f])
        rows[f] = {"psi": round(psi(reference[f].values, current[f].values), 4),
                   "ks_statistic": round(float(ks.statistic), 4),
                   "ks_p_value": float(ks.pvalue)}
    flagged = [f for f, r in rows.items() if r["psi"] > 0.25]
    return {"features": rows, "large_shift_features_psi_gt_0.25": flagged,
            "note": "Immediate drift signals need no labels. True performance "
                    "degradation needs delayed fraud labels, which arrive later."}


if __name__ == "__main__":
    feat = build_features(generate_transactions())
    train, _, test = time_based_split(feat)
    shifted = test.copy()
    shifted["log_amount"] += 1.2            # simulate amounts jumping
    shifted["is_foreign"] = (np.random.default_rng(7).random(len(shifted)) < 0.6).astype(int)
    report = {"reference": "train period", "current": "test period with simulated shift",
              "unshifted_test": drift_report(train, test),
              "shifted_test": drift_report(train, shifted)}
    from pathlib import Path
    save_json(report, Path(__file__).resolve().parent.parent / "mlops/drift_report.json")
    print("large-shift features (simulated):",
          report["shifted_test"]["large_shift_features_psi_gt_0.25"])
    print("large-shift features (real test period):",
          report["unshifted_test"]["large_shift_features_psi_gt_0.25"])
