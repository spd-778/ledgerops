# Model Card — LedgerOps AI Fraud Risk Model v1.0.0
- **Champion:** gradient boosting (HistGradientBoosting), chosen by validation PR-AUC;
  Platt-calibrated on validation; threshold chosen on validation by stated business costs.
  Actual metrics: EXPERIMENT_RESULTS.md (synthetic data — not real-world performance).
- **Intended use:** decision support for a human analyst reviewing flagged transactions.
- **Not intended:** independently approving/rejecting real transactions, credit decisions,
  or any use on real customer data without revalidation, fairness review, and governance approval.
- **Explanations:** SHAP TreeExplainer local/global values; permutation importance cross-check.
- **Risks:** synthetic-data bias, pattern drift, proxy discrimination via country/device features,
  false positives causing customer friction. Mitigations: human-in-the-loop, audit id per prediction,
  drift checks (ai/drift.py), promotion gate requiring a named approver (ai/registry.py).
- **Monitoring:** /metrics Prometheus counters/histogram; drift PSI/KS script; delayed-label
  performance review is planned (true fraud labels arrive late).

## Update 2026-12-16 — challenger + fairness slices
- **Challenger (not promoted):** tuned gradient boosting
  (`ledgerops-ai-1.1.0-candidate`), validation PR-AUC 0.746 vs champion
  0.697, test PR-AUC 0.741, Platt-calibrated, SHAP executed. Registry
  records the promotion recommendation; serving is unchanged until a named
  human approver promotes it. Tuned LightGBM had the best test PR-AUC
  (0.763) but lower validation (0.728) — not selected, to avoid test peeking.
- **Fairness slices:** operational slice analysis executed
  (`ai/fairness.py`, `ai/results/fairness_results.json`). Largest gaps:
  online-channel FPR 4.62% vs mobile 0.46%; domestic recall 0.611 vs
  foreign 1.000. No protected attributes exist in the synthetic data, so
  this is not a protected-group fairness audit; several groups have <5
  fraud cases and are flagged small-sample.
- **Rollout:** shadow mode available in transaction-service (off by
  default, never blocks, logs rule-vs-AI agreement) for pre-promotion evidence.
