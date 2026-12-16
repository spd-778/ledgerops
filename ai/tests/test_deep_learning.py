import numpy as np
import pytest

from ai.data import FEATURES, build_features, generate_transactions, time_based_split
from ai.deep_learning import NumpyAutoencoder, NumpyMLP, _scale


@pytest.fixture(scope="module")
def splits():
    feat = build_features(generate_transactions(n=4000, seed=7))
    tr, va, te = time_based_split(feat)
    Str, Sv, Ste = _scale(tr[FEATURES].values, va[FEATURES].values,
                           te[FEATURES].values)
    return (Str, tr.is_fraud.values, Sv, va.is_fraud.values,
            Ste, te.is_fraud.values)


def test_numpy_mlp_learns_and_early_stops(splits):
    Str, ytr, Sv, yv, Ste, yte = splits
    mlp = NumpyMLP(len(FEATURES), seed=7).fit(Str, ytr, Sv, yv,
                                              epochs=40, patience=6)
    hist = mlp.history
    assert hist["train_loss"][-1] < hist["train_loss"][0]  # loss decreases
    assert mlp.best_epoch is not None and mlp.best_epoch <= len(hist["epoch"])
    p = mlp.predict_proba(Ste)
    assert p.shape == (len(yte),) and np.all((p >= 0) & (p <= 1))
    # fraud rows score higher on average than legitimate rows
    assert p[yte == 1].mean() > p[yte == 0].mean()


def test_numpy_autoencoder_scores_fraud_higher(splits):
    Str, ytr, Sv, yv, Ste, yte = splits
    ae = NumpyAutoencoder(len(FEATURES), seed=7).fit(Str[ytr == 0], epochs=25)
    assert ae.history["train_mse"][-1] < ae.history["train_mse"][0]
    scores = ae.anomaly_score(Ste)
    assert scores.shape == (len(yte),) and np.all(scores >= 0)
    assert scores[yte == 1].mean() > scores[yte == 0].mean()


def test_pytorch_models_if_available(splits):
    torch = pytest.importorskip("torch")  # skips cleanly without torch
    from ai.pytorch_models import FraudAutoencoder, FraudMLP
    mlp, ae = FraudMLP(len(FEATURES)), FraudAutoencoder(len(FEATURES))
    x = torch.zeros(5, len(FEATURES))
    assert mlp(x).shape == (5,)
    assert ae(x).shape == (5, len(FEATURES))
