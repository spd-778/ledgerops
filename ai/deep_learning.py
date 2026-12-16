"""Deep learning from scratch in NumPy (free, CPU, no framework).

Why from scratch? Sai must explain forward pass, backpropagation, dropout,
Adam and early stopping in an interview. Writing the maths once in NumPy
makes every step visible. ai/pytorch_models.py is the industry version of
the same ideas. Same data, same time split, same features, same metrics
as ai/modeling.py so the comparison with gradient boosting is honest.

Run: python -m ai.deep_learning   (writes ai/results/deep_learning_results.json)
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from .data import FEATURES, build_features, generate_transactions, save_json, time_based_split
from .modeling import COST_FN, COST_FP, best_threshold_by_cost, metrics_at

ROOT = Path(__file__).resolve().parent.parent


def _relu(z):
    return np.maximum(z, 0.0)


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


class _Adam:
    """Adam optimiser: adaptive per-parameter learning rates.

    m = EMA of gradient, v = EMA of squared gradient; bias-corrected
    step = lr * m_hat / (sqrt(v_hat) + eps).
    """

    def __init__(self, params, lr=0.003, b1=0.9, b2=0.999, eps=1e-8):
        self.m = [np.zeros_like(p) for p in params]
        self.v = [np.zeros_like(p) for p in params]
        self.lr, self.b1, self.b2, self.eps, self.t = lr, b1, b2, eps, 0

    def step(self, params, grads):
        self.t += 1
        for i, (p, g) in enumerate(zip(params, grads)):
            self.m[i] = self.b1 * self.m[i] + (1 - self.b1) * g
            self.v[i] = self.b2 * self.v[i] + (1 - self.b2) * g * g
            m_hat = self.m[i] / (1 - self.b1 ** self.t)
            v_hat = self.v[i] / (1 - self.b2 ** self.t)
            p -= self.lr * m_hat / (np.sqrt(v_hat) + self.eps)


class NumpyMLP:
    """MLP classifier: input -> 64 -> 32 -> 1, ReLU, dropout, weighted BCE.

    Forward:  a1=ReLU(xW1+b1), a2=ReLU(a1W2+b2), p=sigmoid(a2W3+b3)
    Loss:     weighted binary cross-entropy (fraud rows weigh neg/pos,
              because fraud is ~1.7% of rows)
    Backward: chain rule layer by layer (see fit()); dropout masks are
              reused in the backward pass so dropped units get no gradient.
    """

    def __init__(self, n_features, hidden=(64, 32), dropout=0.30,
                 lr=0.003, seed=42):
        rng = np.random.default_rng(seed)
        dims = [n_features, *hidden, 1]
        # He initialisation: scale sqrt(2/fan_in) suits ReLU units.
        self.W = [rng.normal(0, np.sqrt(2.0 / dims[i]), (dims[i], dims[i + 1]))
                  for i in range(len(dims) - 1)]
        self.b = [np.zeros(dims[i + 1]) for i in range(len(dims) - 1)]
        self.dropout, self.lr, self.rng = dropout, lr, rng
        self.history = {"epoch": [], "train_loss": [], "val_pr_auc": []}
        self.best_epoch = None

    def _forward(self, X, train=False):
        cache, a = [], X
        for i in range(len(self.W) - 1):
            z = a @ self.W[i] + self.b[i]
            h = _relu(z)
            mask = None
            if train and self.dropout > 0:
                mask = (self.rng.random(h.shape) >= self.dropout) / (1 - self.dropout)
                h = h * mask
            cache.append((a, z, mask))
            a = h
        logit = (a @ self.W[-1] + self.b[-1]).ravel()
        cache.append((a, None, None))
        return _sigmoid(logit), cache

    def predict_proba(self, X):
        return self._forward(np.asarray(X, dtype=float), train=False)[0]

    def fit(self, X, y, X_val, y_val, epochs=80, batch=256, patience=10):
        from sklearn.metrics import average_precision_score
        X, y = np.asarray(X, float), np.asarray(y, float)
        pos_w = (y == 0).sum() / max((y == 1).sum(), 1)
        weights = np.where(y == 1, pos_w, 1.0)
        opt = _Adam(self.W + self.b, lr=self.lr)
        best_auc, best_state, bad = -1.0, None, 0
        for epoch in range(epochs):
            order = self.rng.permutation(len(X))
            losses = []
            for s in range(0, len(X), batch):
                idx = order[s:s + batch]
                xb, yb, wb = X[idx], y[idx], weights[idx]
                p, cache = self._forward(xb, train=True)
                eps = 1e-9
                losses.append(float(-np.mean(wb * (yb * np.log(p + eps)
                                                   + (1 - yb) * np.log(1 - p + eps)))))
                # dL/dlogit for weighted BCE+sigmoid simplifies to w*(p-y)/n
                delta = (wb * (p - yb) / len(idx)).reshape(-1, 1)
                grads_W, grads_b = [None] * len(self.W), [None] * len(self.b)
                for i in reversed(range(len(self.W))):
                    a_prev, z, mask = cache[i]
                    grads_W[i] = a_prev.T @ delta
                    grads_b[i] = delta.sum(axis=0)
                    if i > 0:
                        delta = delta @ self.W[i].T
                        if cache[i - 1][2] is not None:
                            delta = delta * cache[i - 1][2]
                        delta = delta * (cache[i - 1][1] > 0)  # ReLU derivative
                opt.step(self.W + self.b, grads_W + grads_b)
            val_auc = float(average_precision_score(y_val, self.predict_proba(X_val)))
            self.history["epoch"].append(epoch + 1)
            self.history["train_loss"].append(round(float(np.mean(losses)), 5))
            self.history["val_pr_auc"].append(round(val_auc, 5))
            if val_auc > best_auc + 1e-4:
                best_auc, bad, self.best_epoch = val_auc, 0, epoch + 1
                best_state = ([w.copy() for w in self.W], [b.copy() for b in self.b])
            else:
                bad += 1
                if bad >= patience:  # early stopping: val stopped improving
                    break
        if best_state is not None:  # restore best-validation weights
            self.W, self.b = best_state
        return self


class NumpyAutoencoder:
    """Autoencoder anomaly detector: 20 -> 32 -> 8 -> 32 -> 20.

    Trained ONLY on legitimate transactions to reconstruct them (MSE loss).
    Fraud does not fit the learned pattern, so reconstruction error is the
    anomaly score. Threshold is chosen on validation by business cost.
    """

    def __init__(self, n_features, hidden=32, bottleneck=8, lr=0.003, seed=42):
        rng = np.random.default_rng(seed)
        dims = [n_features, hidden, bottleneck, hidden, n_features]
        self.W = [rng.normal(0, np.sqrt(2.0 / dims[i]), (dims[i], dims[i + 1]))
                  for i in range(4)]
        self.b = [np.zeros(dims[i + 1]) for i in range(4)]
        self.lr, self.rng = lr, rng
        self.history = {"epoch": [], "train_mse": []}

    def _forward(self, X):
        cache, a = [], X
        for i in range(3):
            z = a @ self.W[i] + self.b[i]
            cache.append((a, z))
            a = _relu(z)
        out = a @ self.W[3] + self.b[3]  # linear output (features are scaled)
        cache.append((a, None))
        return out, cache

    def anomaly_score(self, X):
        X = np.asarray(X, float)
        recon, _ = self._forward(X)
        return np.mean((X - recon) ** 2, axis=1)

    def fit(self, X_legit, epochs=60, batch=256):
        X = np.asarray(X_legit, float)
        opt = _Adam(self.W + self.b, lr=self.lr)
        for epoch in range(epochs):
            order = self.rng.permutation(len(X))
            mses = []
            for s in range(0, len(X), batch):
                xb = X[order[s:s + batch]]
                recon, cache = self._forward(xb)
                mses.append(float(np.mean((xb - recon) ** 2)))
                delta = 2.0 * (recon - xb) / (len(xb) * X.shape[1])
                grads_W, grads_b = [None] * 4, [None] * 4
                for i in reversed(range(4)):
                    a_prev = cache[i][0]
                    grads_W[i] = a_prev.T @ delta
                    grads_b[i] = delta.sum(axis=0)
                    if i > 0:
                        delta = (delta @ self.W[i].T) * (cache[i - 1][1] > 0)
                opt.step(self.W + self.b, grads_W + grads_b)
            self.history["epoch"].append(epoch + 1)
            self.history["train_mse"].append(round(float(np.mean(mses)), 6))
        return self


def _threshold_by_cost_scores(y, scores):
    """Business-cost threshold over score quantiles (validation only)."""
    best_t, best_c = float(np.median(scores)), float("inf")
    for t in np.quantile(scores, np.linspace(0.50, 0.999, 200)):
        pred = scores >= t
        fp = int(((pred == 1) & (y == 0)).sum())
        fn = int(((pred == 0) & (y == 1)).sum())
        cost = fp * COST_FP + fn * COST_FN
        if cost < best_c:
            best_c, best_t = cost, float(t)
    return best_t


def _scale(train, *others):
    mu, sd = train.mean(axis=0), train.std(axis=0) + 1e-9
    return [(x - mu) / sd for x in (train, *others)]


def run_deep_learning(train, val, test, seed=42) -> dict:
    Xtr, ytr = train[FEATURES].values, train["is_fraud"].values
    Xv, yv = val[FEATURES].values, val["is_fraud"].values
    Xte, yte = test[FEATURES].values, test["is_fraud"].values
    Str, Sv, Ste = _scale(Xtr, Xv, Xte)
    out = {}

    t0 = time.perf_counter()
    mlp = NumpyMLP(len(FEATURES), seed=seed).fit(Str, ytr, Sv, yv)
    pv, pte = mlp.predict_proba(Sv), mlp.predict_proba(Ste)
    thr = best_threshold_by_cost(yv, pv)
    out["numpy_mlp"] = {
        "validation": metrics_at(yv, pv, thr), "test": metrics_at(yte, pte, thr),
        "best_epoch": mlp.best_epoch, "epochs_run": len(mlp.history["epoch"]),
        "history": mlp.history, "train_seconds": round(time.perf_counter() - t0, 2),
        "architecture": "20-64-32-1 ReLU, dropout 0.30, Adam lr 0.003, weighted BCE, early stopping on val PR-AUC",
    }

    t0 = time.perf_counter()
    ae = NumpyAutoencoder(len(FEATURES), seed=seed).fit(Str[ytr == 0])
    sv, ste = ae.anomaly_score(Sv), ae.anomaly_score(Ste)
    thr_ae = _threshold_by_cost_scores(yv, sv)
    out["numpy_autoencoder"] = {
        "validation": metrics_at(yv, sv, thr_ae), "test": metrics_at(yte, ste, thr_ae),
        "history": ae.history, "train_seconds": round(time.perf_counter() - t0, 2),
        "architecture": "20-32-8-32-20 ReLU, MSE, trained on legitimate train rows only; score=reconstruction error",
        "note": "threshold in reconstruction-error units, chosen on validation by business cost",
    }

    # Advanced gradient boosting libraries, if installed (optional deps).
    pos_w = float((ytr == 0).sum() / max((ytr == 1).sum(), 1))
    try:
        from xgboost import XGBClassifier
        t0 = time.perf_counter()
        xgb = XGBClassifier(n_estimators=400, max_depth=4, learning_rate=0.05,
                            subsample=0.9, colsample_bytree=0.9,
                            scale_pos_weight=pos_w, eval_metric="aucpr",
                            random_state=seed, n_jobs=2)
        xgb.fit(Xtr, ytr)
        pv, pte = xgb.predict_proba(Xv)[:, 1], xgb.predict_proba(Xte)[:, 1]
        thr = best_threshold_by_cost(yv, pv)
        out["xgboost"] = {"validation": metrics_at(yv, pv, thr),
                          "test": metrics_at(yte, pte, thr),
                          "train_seconds": round(time.perf_counter() - t0, 2)}
    except Exception as exc:
        out["xgboost"] = {"available": False, "reason": f"{type(exc).__name__}: {exc}"[:200]}
    try:
        from lightgbm import LGBMClassifier
        t0 = time.perf_counter()
        lgbm = LGBMClassifier(n_estimators=400, learning_rate=0.05, num_leaves=31,
                              class_weight="balanced", random_state=seed,
                              n_jobs=2, verbose=-1)
        lgbm.fit(Xtr, ytr)
        pv, pte = lgbm.predict_proba(Xv)[:, 1], lgbm.predict_proba(Xte)[:, 1]
        thr = best_threshold_by_cost(yv, pv)
        out["lightgbm"] = {"validation": metrics_at(yv, pv, thr),
                           "test": metrics_at(yte, pte, thr),
                           "train_seconds": round(time.perf_counter() - t0, 2)}
    except Exception as exc:
        out["lightgbm"] = {"available": False, "reason": f"{type(exc).__name__}: {exc}"[:200]}
    return out


def main(n=12000, seed=42):
    feat = build_features(generate_transactions(n=n, seed=seed))
    train, val, test = time_based_split(feat)
    results = run_deep_learning(train, val, test, seed=seed)
    # PyTorch twin, only if torch is installed (optional, CPU).
    try:
        from .pytorch_models import run_pytorch
        results.update(run_pytorch(train, val, test, seed=seed))
    except Exception as exc:
        results["pytorch"] = {"available": False,
                              "reason": f"{type(exc).__name__}: {exc}"[:300]}
    payload = {"dataset": {"kind": "synthetic", "n": n, "seed": seed,
                           "warning": "Synthetic teaching data; not real-world performance."},
               "models": results}
    save_json(payload, ROOT / "ai/results/deep_learning_results.json")
    for name, res in results.items():
        if "test" in res:
            m = res["test"]
            print(f"{name}: test PR-AUC={m['pr_auc']:.3f} ROC-AUC={m['roc_auc']:.3f} "
                  f"P={m['precision']:.3f} R={m['recall']:.3f} F1={m['f1']:.3f}")
        else:
            print(f"{name}: not executed ({res.get('reason', 'unavailable')})")
    return payload


if __name__ == "__main__":
    main()
