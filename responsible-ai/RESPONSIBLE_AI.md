# Responsible AI — LedgerOps AI Core
- **Human oversight:** the model advises; a human analyst decides. No auto-approval/rejection of
  real transactions. The assistant is read-only and refuses SQL, record modification, and
  transaction authorisation (tested).
- **Transparency:** every prediction returns score, band, top contributing features (SHAP),
  model name/version, audit id, timestamp. Model card + data card document limits.
- **Privacy:** synthetic data only in this project; PII redaction in the assistant
  (card/email/phone/account patterns); data minimisation by design (20 pre-transaction features).
- **Fairness:** operational slice analysis executed (`ai/fairness.py`): error rates by
  geography/channel/merchant-risk/account-age/device/amount band on synthetic test data
  (e.g. online FPR 4.62% vs mobile 0.46%; domestic recall 0.611 vs foreign 1.000).
  Country/device features can act as proxies and need review before any real use.
  No protected attributes are in the synthetic data, so no protected-group fairness
  claim is made — that audit needs lawful governed data and is planned. Say exactly
  that in an interview.
- **Security:** prompt-injection detection, refusal rules, no secrets in repo, env-based LLM config.
- **Governance:** candidate → validation review → named human approver → champion. Retraining
  never auto-promotes. Canadian guidance (e.g. OSFI model risk expectations, PIPEDA privacy
  principles) is relevant context for a real bank; this project does not claim compliance.
