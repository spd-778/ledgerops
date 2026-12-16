"""Shadow-mode tests: off by default, never blocks, logs comparison."""
from app.shadow import shadow_enabled, shadow_predict


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


def test_shadow_off_by_default_makes_no_call(monkeypatch):
    monkeypatch.delenv("AI_SHADOW_MODE", raising=False)
    assert shadow_enabled() is False

    def exploding_post(*args, **kwargs):
        raise AssertionError("HTTP must not be called when shadow is off")

    assert shadow_predict("TXN-1", 100, 5000, "APPROVED",
                          post=exploding_post) is None


def test_shadow_agreement_and_disagreement(monkeypatch):
    monkeypatch.setenv("AI_SHADOW_MODE", "true")

    def post_high(url, json, timeout):
        assert url.endswith("/predict") and timeout <= 1.0
        return FakeResponse(200, {"decision_band": "HIGH_RISK_REVIEW",
                                  "risk_score": 91.0,
                                  "model_version": "ledgerops-ai-1.0.0"})

    out = shadow_predict("TXN-2", 8500, 9000, "APPROVED", post=post_high)
    assert out["ai_decision_band"] == "HIGH_RISK_REVIEW"
    assert out["agree"] is False  # rules approved, AI would flag
    assert out["shadow_only"] is True

    def post_low(url, json, timeout):
        return FakeResponse(200, {"decision_band": "LOW_RISK", "risk_score": 2.0})

    out = shadow_predict("TXN-3", 50, 5000, "APPROVED", post=post_low)
    assert out["agree"] is True


def test_shadow_failure_never_blocks(monkeypatch):
    monkeypatch.setenv("AI_SHADOW_MODE", "1")

    def post_down(url, json, timeout):
        raise ConnectionError("ai-service down")

    # ai-service down: returns None, does not raise, transaction proceeds
    assert shadow_predict("TXN-4", 100, 5000, "APPROVED", post=post_down) is None

    def post_500(url, json, timeout):
        return FakeResponse(500)

    assert shadow_predict("TXN-5", 100, 5000, "REJECTED", post=post_500) is None
