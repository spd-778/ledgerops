"""Tests for advanced ML search, fairness slices, RAG upgrades, LLMOps."""
import numpy as np
import pandas as pd
import pytest

from ai.advanced_ml import _sample_params, search_one
from ai.data import build_features, generate_transactions, time_based_split
from ai.fairness import fairness_report, group_metrics, slice_labels
from genai.evaluate import retrieval_comparison
from genai.rag import (KnowledgeBase, estimate_usage, get_prompt_version,
                       rollback_prompt)


@pytest.fixture(scope="module")
def splits():
    feat = build_features(generate_transactions(n=3000, seed=1))
    return time_based_split(feat)


def test_random_search_is_seeded_and_bounded(splits):
    rng_a, rng_b = np.random.default_rng(42), np.random.default_rng(42)
    assert _sample_params(rng_a, "gradient_boosting_tuned") == \
        _sample_params(rng_b, "gradient_boosting_tuned")
    train, val, _ = splits
    best, trials = search_one("gradient_boosting_tuned", train, val, seed=1)
    assert len(trials) == 17
    assert trials[0]["trial"] == best["trial"]  # sorted best-first
    assert 0.0 <= best["validation_pr_auc"] <= 1.0
    assert any(t["trial"] == 0 for t in trials)  # baseline included


def test_fairness_group_metrics_and_slices():
    y = np.array([1, 1, 0, 0, 0, 0])
    pred = np.array([1, 0, 1, 0, 0, 0])
    m = group_metrics(y, pred)
    assert m["recall_tpr"] == 0.5 and m["false_positive_rate"] == 0.25
    raw = generate_transactions(n=500, seed=2)
    slices = slice_labels(raw)
    assert set(slices.columns) == {"geography", "channel", "merchant_risk_tier",
                                   "account_age_band", "device", "amount_band"}
    proba = np.linspace(0, 1, len(raw))
    report = fairness_report(raw["is_fraud"].values, proba, 0.5, slices)
    assert report["overall"]["n"] == 500
    for data in report["slices"].values():
        assert sum(g["n"] for g in data["groups"].values()) == 500


def test_svd_retrieval_and_method_comparison():
    kb = KnowledgeBase()
    assert kb.embedding_dim >= 2
    for method in ("hybrid", "svd", "hybrid_svd"):
        hits = kb.search("transaction velocity burst", top_k=4, method=method)
        assert hits and hits[0]["retrieval_method"] == method
    with pytest.raises(ValueError):
        kb.search("velocity", method="nope")
    comparison = retrieval_comparison(kb)
    for method in ("hybrid", "svd", "hybrid_svd"):
        assert 0.0 <= comparison[method]["hit_at_4"] <= 1.0
        assert 0.0 <= comparison[method]["mrr"] <= 1.0


def test_prompt_registry_rollback_and_usage_cost():
    current = get_prompt_version("1.1.0")
    assert current["version"] == "1.1.0"
    rolled = rollback_prompt("1.0.0")
    assert rolled["rolled_back_to"] == "1.0.0"
    assert "read-only" in rolled["investigation_assistant"]["system"]
    with pytest.raises(KeyError):
        rollback_prompt("9.9.9")
    usage = estimate_usage("what is velocity?", [{"text": "velocity is a burst"}],
                           "velocity means many transactions", "local-extractive")
    assert usage["estimated_total_tokens"] > 0
    assert usage["estimated_cost_cad"] == 0.0
    paid = estimate_usage("q", [], "a", "openai-compatible")
    assert paid["estimated_cost_cad"] is None  # never invent a price
