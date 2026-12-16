"""Shadow-mode AI scoring for the transaction service.

OFF by default (AI_SHADOW_MODE unset/false): behaviour is byte-for-byte the
old rule-based flow. When enabled, after the existing fraud check the
transaction service also asks ai-service for a risk score, logs how the AI
band compares with the rule decision, and then IGNORES the AI answer for
the actual transaction outcome. Shadow mode exists to collect agreement /
disagreement evidence before any promotion decision.

Safety rules (tested):
- Failure, timeout, or a bad response from ai-service never blocks or
  changes a transaction. This function never raises.
- Short timeout (AI_SHADOW_TIMEOUT_SECONDS, default 0.5s) so shadow mode
  cannot add meaningful latency to the payment path.
- The AI score is decision support evidence only; a human still decides.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

logger = logging.getLogger("ledgerops.transaction-service.shadow")


def shadow_enabled() -> bool:
    return os.getenv("AI_SHADOW_MODE", "false").strip().lower() in ("1", "true", "yes")


def _ai_url() -> str:
    return os.getenv("AI_SERVICE_URL", "http://127.0.0.1:8004").rstrip("/")


def _timeout() -> float:
    try:
        return float(os.getenv("AI_SHADOW_TIMEOUT_SECONDS", "0.5"))
    except ValueError:
        return 0.5


def build_shadow_payload(transaction_id, amount, balance_before,
                         account_age_days=1000):
    """Fields the transaction service actually knows. Merchant/device/country
    are not in the transaction request, so defaults are sent and flagged —
    shadow scores are therefore approximate until those fields exist."""
    now = datetime.now(timezone.utc)
    return {
        "transaction_id": transaction_id,
        "amount": float(amount),
        "balance_before": float(balance_before) if balance_before else 5000.0,
        "hour": now.hour,
        "account_age_days": int(account_age_days),
        "device_age_days": 400,       # unknown in this service: default
        "country": "CA",              # unknown in this service: default
        "channel": "pos",             # unknown in this service: default
        "merchant_category": "grocery",  # unknown in this service: default
    }


def shadow_predict(transaction_id, amount, balance_before, rule_decision,
                   account_age_days=1000, post=None):
    """Ask ai-service for a shadow score. Returns a comparison dict or None.

    rule_decision: existing fraud-service decision ("APPROVED"/"REVIEW"/
    "REJECTED"). Never raises; None means shadow off or unavailable."""
    if not shadow_enabled():
        return None
    if post is None:
        import requests
        post = requests.post
    payload = build_shadow_payload(transaction_id, amount, balance_before,
                                   account_age_days)
    try:
        resp = post(f"{_ai_url()}/predict", json=payload, timeout=_timeout())
        if resp.status_code != 200:
            logger.warning("ai_shadow_unavailable transaction_id=%s status=%s",
                           transaction_id, resp.status_code)
            return None
        data = resp.json()
    except Exception as exc:  # shadow must never break a transaction
        logger.warning("ai_shadow_failed transaction_id=%s error=%s",
                       transaction_id, type(exc).__name__)
        return None
    ai_band = data.get("decision_band", "UNKNOWN")
    rule_flagged = rule_decision in ("REVIEW", "REJECTED")
    ai_flagged = ai_band != "LOW_RISK"
    comparison = {
        "transaction_id": transaction_id,
        "rule_decision": rule_decision,
        "ai_decision_band": ai_band,
        "ai_risk_score": data.get("risk_score"),
        "ai_model_version": data.get("model_version"),
        "agree": rule_flagged == ai_flagged,
        "shadow_only": True,
        "note": "Shadow score logged for comparison; it did not affect this transaction.",
    }
    logger.info(
        "ai_shadow_comparison transaction_id=%s rule=%s ai_band=%s "
        "ai_score=%s agree=%s",
        transaction_id, rule_decision, ai_band, data.get("risk_score"),
        comparison["agree"])
    return comparison
