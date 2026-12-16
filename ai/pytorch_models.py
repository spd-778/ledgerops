"""PyTorch (CPU) twin of ai/deep_learning.py -- industry implementation.

Same data/split/features/metrics. Optional dependency: install free CPU
build with  pip install -r ai/requirements-deep-learning.txt
(or: pip install torch --index-url https://download.pytorch.org/whl/cpu)

Interview mapping to the NumPy version:
  nn.Linear + ReLU + Dropout  = our manual W/b, _relu, dropout mask
  loss.backward()             = our manual chain-rule gradients
  torch.optim.Adam            = our _Adam class
  BCEWithLogitsLoss(pos_weight) = weighted BCE (fraud is rare)
  early stopping on val PR-AUC = same loop, best-state restore
"""
from __future__ import annotations

import copy
import time

import numpy as np

from .data import FEATURES
from .deep_learning import _scale, _threshold_by_cost_scores
from .modeling import best_threshold_by_cost, metrics_at

try:
    import torch
    from torch import nn
    from torch.utils.data import DataLoader, TensorDataset
    TORCH_AVAILABLE = True
except Exception:  # torch not installed: module still imports, tests skip
    torch = None
    TORCH_AVAILABLE = False


if TORCH_AVAILABLE:
    class FraudMLP(nn.Module):
        """20 -> 64 -> 32 -> 1 logit. Sigmoid lives in the loss
        (BCEWithLogitsLoss is numerically stabler than sigmoid+BCE)."""

        def __init__(self, n_features, dropout=0.30):
            super().__init__()
            self.net = nn.Sequential(
                nn.Linear(n_features, 64), nn.ReLU(), nn.Dropout(dropout),
                nn.Linear(64, 32), nn.ReLU(), nn.Dropout(dropout),
                nn.Linear(32, 1),
            )

        def forward(self, x):
            return self.net(x).squeeze(-1)

    class FraudAutoencoder(nn.Module):
        """20 -> 32 -> 8 -> 32 -> 20, trained on legitimate rows only."""

        def __init__(self, n_features):
            super().__init__()
            self.encoder = nn.Sequential(
                nn.Linear(n_features, 32), nn.ReLU(),
                nn.Linear(32, 8), nn.ReLU())
            self.decoder = nn.Sequential(
                nn.Linear(8, 32), nn.ReLU(), nn.Linear(32, n_features))

        def forward(self, x):
            return self.decoder(self.encoder(x))


def _loader(X, y=None, batch=256, shuffle=True, seed=42):
    tensors = [torch.tensor(np.asarray(X, dtype=np.float32))]
    if y is not None:
        tensors.append(torch.tensor(np.asarray(y, dtype=np.float32)))
    gen = torch.Generator().manual_seed(seed)
    return DataLoader(TensorDataset(*tensors), batch_size=batch,
                      shuffle=shuffle, generator=gen if shuffle else None)


def run_pytorch(train, val, test, seed=42, epochs=80, patience=10) -> dict:
    if not TORCH_AVAILABLE:
        return {"pytorch": {"available": False, "reason": "torch not installed"}}
    from sklearn.metrics import average_precision_score
    torch.manual_seed(seed)
    np.random.seed(seed)
    Xtr, ytr = train[FEATURES].values, train["is_fraud"].values.astype(float)
    Xv, yv = val[FEATURES].values, val["is_fraud"].values
    Xte, yte = test[FEATURES].values, test["is_fraud"].values
    Str, Sv, Ste = _scale(Xtr, Xv, Xte)
    out = {}

    # --- MLP classifier ---
    t0 = time.perf_counter()
    model = FraudMLP(len(FEATURES))
    pos_weight = torch.tensor([(ytr == 0).sum() / max((ytr == 1).sum(), 1)],
                              dtype=torch.float32)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    opt = torch.optim.Adam(model.parameters(), lr=0.003)
    history = {"epoch": [], "train_loss": [], "val_pr_auc": []}
    best_auc, best_state, best_epoch, bad = -1.0, None, None, 0
    Xv_t = torch.tensor(Sv, dtype=torch.float32)
    for epoch in range(epochs):
        model.train()
        losses = []
        for xb, yb in _loader(Str, ytr, seed=seed + epoch):
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()   # autograd = the chain rule we wrote by hand
            opt.step()        # Adam update
            losses.append(float(loss.item()))
        model.eval()
        with torch.no_grad():
            pv = torch.sigmoid(model(Xv_t)).numpy()
        val_auc = float(average_precision_score(yv, pv))
        history["epoch"].append(epoch + 1)
        history["train_loss"].append(round(float(np.mean(losses)), 5))
        history["val_pr_auc"].append(round(val_auc, 5))
        if val_auc > best_auc + 1e-4:
            best_auc, best_epoch, bad = val_auc, epoch + 1, 0
            best_state = copy.deepcopy(model.state_dict())
        else:
            bad += 1
            if bad >= patience:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        pv = torch.sigmoid(model(Xv_t)).numpy()
        pte = torch.sigmoid(model(torch.tensor(Ste, dtype=torch.float32))).numpy()
    thr = best_threshold_by_cost(yv, pv)
    out["pytorch_mlp"] = {
        "validation": metrics_at(yv, pv, thr), "test": metrics_at(yte, pte, thr),
        "best_epoch": best_epoch, "epochs_run": len(history["epoch"]),
        "history": history, "train_seconds": round(time.perf_counter() - t0, 2),
        "torch_version": torch.__version__, "device": "cpu",
        "architecture": "nn.Sequential 20-64-32-1 ReLU Dropout(0.30), Adam lr 0.003, BCEWithLogitsLoss(pos_weight), early stopping on val PR-AUC",
    }

    # --- Autoencoder anomaly detector ---
    t0 = time.perf_counter()
    ae = FraudAutoencoder(len(FEATURES))
    opt = torch.optim.Adam(ae.parameters(), lr=0.003)
    mse = nn.MSELoss()
    ae_history = {"epoch": [], "train_mse": []}
    legit = Str[ytr == 0]
    for epoch in range(60):
        ae.train()
        losses = []
        for (xb,) in _loader(legit, seed=seed + epoch):
            opt.zero_grad()
            loss = mse(ae(xb), xb)
            loss.backward()
            opt.step()
            losses.append(float(loss.item()))
        ae_history["epoch"].append(epoch + 1)
        ae_history["train_mse"].append(round(float(np.mean(losses)), 6))
    ae.eval()

    def score(X):
        with torch.no_grad():
            Xt = torch.tensor(X, dtype=torch.float32)
            return torch.mean((Xt - ae(Xt)) ** 2, dim=1).numpy()

    sv, ste = score(Sv), score(Ste)
    thr_ae = _threshold_by_cost_scores(yv, sv)
    out["pytorch_autoencoder"] = {
        "validation": metrics_at(yv, sv, thr_ae),
        "test": metrics_at(yte, ste, thr_ae),
        "history": ae_history, "train_seconds": round(time.perf_counter() - t0, 2),
        "torch_version": torch.__version__, "device": "cpu",
        "architecture": "20-32-8-32-20 ReLU, MSELoss, legitimate train rows only; score=reconstruction error",
    }
    return out
