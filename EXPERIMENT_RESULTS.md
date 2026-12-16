# Experiment Results — LedgerOps AI Core

> **Synthetic data warning.** All numbers below come from the seeded synthetic
> generator in `ai/data.py` (n=12000, seed=42,
> fingerprint `d0c285e3779a85b0`). They prove the pipeline works and
> let Sai practise explaining it. They are **not** real-world fraud performance.

## Setup
- Time-based split (never shuffled): train 8400, validation 1800, test 1800.
- Fraud rate: train 1.79%, validation 1.61%, test 1.67%.
- Champion chosen by **validation PR-AUC**. Threshold chosen on validation by business cost
  (false positive = CAD 25 analyst/friction cost,
  false negative = CAD 500 missed-fraud cost — stated assumptions).
- Probability calibrated with Platt scaling fitted on validation only.
- EDA: median amount legit CAD 68 vs fraud CAD 257;
  Mann-Whitney U p = 2.46e-38 (fraud amounts larger in the generator).

## Test-set comparison (unseen test data, touched once)
| Model | PR-AUC | ROC-AUC | Precision | Recall | F1 | Balanced acc | FPR | Cost / 1000 txn (CAD) |
|---|---|---|---|---|---|---|---|---|
| rule_based_baseline | 0.026 | 0.530 | 0.133 | 0.067 | 0.089 | 0.530 | 0.007 | 7958 |
| logistic_regression | 0.422 | 0.945 | 0.358 | 0.800 | 0.495 | 0.888 | 0.024 | 2264 |
| decision_tree | 0.556 | 0.856 | 0.368 | 0.700 | 0.483 | 0.840 | 0.020 | 3000 |
| random_forest | 0.694 | 0.942 | 0.232 | 0.733 | 0.352 | 0.846 | 0.041 | 3236 |
| gradient_boosting | 0.734 | 0.968 | 0.595 | 0.733 | 0.657 | 0.862 | 0.008 | 2431 |
| svm_rbf | 0.318 | 0.938 | 0.152 | 0.833 | 0.256 | 0.877 | 0.079 | 3333 |

Rule baseline = existing fraud-service thresholds (flag at >= CAD 2,000). It catches very
little synthetic fraud because most injected fraud is below CAD 2,000 — amount alone is a weak signal.

## Champion: gradient_boosting (calibrated)
- Threshold 0.040; precision 0.434, recall 0.767, F1 0.554,
  PR-AUC 0.733, ROC-AUC 0.960, accuracy 0.979 (reported, not used for selection).
- Confusion matrix: TP 23, FP 30, FN 7, TN 1740.
- Calibration: Brier 0.0072,
  expected calibration error 0.0026.
- Plain words: of every 100 transactions it flags, about 43 are fraud in this
  synthetic test set, and it catches about 77 of every 100 frauds. The rest is analyst workload
  vs missed fraud — that trade-off is a business decision, set by the cost assumptions.

## Secondary experiments
- Isolation Forest (unsupervised, trained on legitimate train rows): test ROC-AUC 0.864, PR-AUC 0.383. Weaker than supervised models here, as expected — it never sees labels.
- KMeans account segmentation (k=4, log count/amount features):

| Segment | Accounts | Mean txn count | Mean amount (CAD) | Fraud rate |
|---|---|---|---|---|
| 0 | 134 | 21.2 | 387 | 3.460% |
| 1 | 138 | 15.0 | 129 | 0.450% |
| 2 | 192 | 23.6 | 106 | 1.640% |
| 3 | 136 | 18.9 | 46 | 0.480% |

## Explainability (executed)
SHAP available: **True** (TreeExplainer). Global mean |SHAP| on validation sample:

| Feature | Mean \|SHAP\| |
|---|---|
| amount_to_balance | 1.2773 |
| device_age_days_log | 0.9237 |
| is_foreign | 0.8435 |
| log_amount | 0.6402 |
| is_online | 0.4915 |
| merchant_risk | 0.4420 |
| account_age_days_log | 0.3445 |
| hour | 0.3114 |

Permutation importance (validation, PR-AUC drop) cross-check:

| Feature | Importance |
|---|---|
| amount_to_balance | 0.6201 |
| device_age_days_log | 0.4385 |
| merchant_risk | 0.0961 |
| log_amount | 0.0350 |
| is_foreign | 0.0313 |
| is_online | 0.0290 |
| amount_vs_past_median | 0.0114 |
| is_new_device | 0.0042 |

## RAG evaluation (executed, 18 cases)
- Retrieval hit rate @4: 100%; refusal correctness: 100%;
  citation presence in answered: 100%; mean latency 0.9 ms.
- Provider: local-extractive (offline, no API key). Small synthetic knowledge base, so treat 100% as a smoke result, not a benchmark.

## Drift check (executed)
- Real test period vs train: large-shift features (PSI > 0.25): none.
- Simulated shifted sample: ['log_amount'] correctly flagged.

## MLflow (executed)
{
  "executed": true,
  "run_id": "1fadb0141e2a40cdb8552a8152cc754d",
  "tracking_uri": "sqlite:///mlops/mlflow.db (local, gitignored)",
  "note": "Local file store, gitignored. No paid tracking server."
}

## Limitations
Synthetic patterns are simpler and cleaner than real fraud; one seed; no LSTM/Transformer
yet; embeddings are local SVD, not a trained embedding model (see PROGRESS.md). Do not quote these
metrics as production performance in an interview — quote the method.

## Deep learning + XGBoost/LightGBM (executed 2026-12-16, CPU, $0)
Same synthetic data (n=12000, seed=42), same time split, same 20 features,
threshold chosen on validation by the same business-cost rule. Raw results:
`ai/results/deep_learning_results.json` (`python -m ai.deep_learning`).
PyTorch 2.15.0+cpu was installed free (CPU wheel) and executed; XGBoost
3.4.1 and LightGBM 4.7.0 also executed. All are optional dependencies
(`ai/requirements-deep-learning.txt`), not core requirements.

| Model | Val PR-AUC | Test PR-AUC | Test ROC-AUC | Precision | Recall | F1 | Cost/1000 (CAD) |
|---|---|---|---|---|---|---|---|
| gradient_boosting (serving champion, calibrated) | 0.698 | 0.733 | 0.960 | 0.434 | 0.767 | 0.554 | 2361 |
| lightgbm | **0.742** | **0.756** | 0.972 | 0.778 | 0.700 | 0.737 | 2583 |
| xgboost | 0.695 | 0.754 | 0.974 | 0.255 | 0.800 | 0.387 | 2639 |
| pytorch_mlp | 0.685 | 0.720 | 0.963 | 0.500 | 0.733 | 0.595 | 2528 |
| numpy_mlp (from scratch) | 0.643 | 0.707 | 0.965 | 0.418 | 0.767 | 0.541 | 2389 |
| numpy_autoencoder | 0.341 | 0.368 | 0.885 | 0.236 | 0.700 | 0.353 | 3444 |
| pytorch_autoencoder | 0.245 | 0.368 | 0.884 | 0.216 | 0.633 | 0.322 | 4014 |
| isolation_forest (earlier) | — | 0.383 | 0.864 | — | — | — | — |

Honest reading (say this in the interview):
- Deep learning did **not** beat gradient boosting here. The PyTorch MLP
  (test PR-AUC 0.720) and NumPy MLP (0.707) are close to the champion
  (0.733) but not better — expected on small tabular data, where tree
  boosting is very strong. That is a finding, not a failure.
- Autoencoders (0.368) are far weaker than supervised models, similar to
  isolation forest: they never see fraud labels. Useful only as a
  label-free second signal.
- **LightGBM has the best validation PR-AUC (0.742)** and best test F1, so
  it is the leading candidate to replace the serving champion — but it is
  NOT promoted yet: calibration, SHAP wiring and registry promotion are a
  deliberate next step with human approval, not a silent swap.
- Threshold choice moves precision/recall a lot (XGBoost: recall 0.800,
  precision 0.255). Compare models on PR-AUC first, then choose the
  operating point by business cost.
- NumPy MLP: best epoch 26 (early stopping), train loss 1.249 -> 0.231.
  PyTorch MLP: best epoch 29. Autoencoder MSE 1.171 -> 0.088 (NumPy).

## Hyperparameter search + champion-challenger (executed, seeded)
`python -m ai.advanced_ml` — randomized search scored on validation PR-AUC
(baseline settings = trial 0), Platt calibration + cost threshold on
validation, test touched once. Raw: `ai/results/advanced_ml_results.json`.

| Model | Trials | Baseline val PR-AUC | Best val PR-AUC | Test PR-AUC | Test precision | Test recall | Test F1 | Cost/1000 CAD | ECE |
|---|---|---|---|---|---|---|---|---|---|
| gradient_boosting_tuned (challenger) | 17 | 0.698 | **0.746** | 0.741 | 0.278 | 0.833 | 0.417 | 2292 | 0.0037 |
| lightgbm_tuned | 17 | 0.701 | 0.728 | **0.763** | 0.365 | 0.767 | 0.495 | 2500 | 0.0036 |
| random_forest_tuned | 13 | 0.689 | 0.708 | 0.663 | 0.338 | 0.767 | 0.469 | 2569 | 0.0040 |
| gradient_boosting (serving champion) | — | — | 0.697 | 0.733 | 0.434 | 0.767 | 0.554 | 2361 | 0.0026 |

Best settings: tuned GB max_iter=300, lr=0.03, max_leaf_nodes=15,
min_samples_leaf=20, l2=1.0 (trial 7). Tuned LightGBM n_estimators=600,
lr=0.03, num_leaves=15, min_child_samples=40, subsample=0.9,
colsample_bytree=0.8, reg_lambda=1.0 (trial 10). Note the untuned LightGBM
in the deep-learning run used class_weight="balanced" (val PR-AUC 0.742);
the search used scale_pos_weight — different imbalance handling, so the
numbers are not directly comparable. Tuning helped every model on
validation vs its own baseline, but validation-selected winners do not
always win on test (LightGBM tuned has the best test PR-AUC, tuned GB the
best validation). That gap is exactly why promotion is a human decision.
Challenger SHAP (TreeExplainer, executed) top features: amount_to_balance
0.922, is_foreign 0.727, device_age_days_log 0.574, log_amount 0.523,
is_online 0.448 (mean |SHAP|, validation sample).
**Recommendation recorded in registry, NOT auto-promoted:** promote
gradient_boosting_tuned after human review (val PR-AUC 0.746 vs 0.697);
serving champion unchanged until Sai approves. Challenger artifact saved
gitignored with SHA-256 sidecar, same shape ai-service loads.

## Fairness slice analysis (executed, operational slices only)
`python -m ai.fairness` → `ai/results/fairness_results.json`. The synthetic
data has NO protected attributes, so this is not a protected-group fairness
audit. Serving champion on test (n=1800, 30 fraud): overall flag rate 2.9%,
precision 0.434, recall 0.767, FPR 1.69%.
- Geography: domestic flag rate 3.7% (recall 0.611, FPR 2.70%) vs foreign
  1.9% (recall 1.000, FPR 0.27%) — FPR ratio ≈9.9×. Foreign fraud in the
  generator is more extreme, so it is easier to catch with fewer false
  alarms; domestic fraud looks more ordinary. Do not read this as a real
  geography effect.
- Channel: online flag rate 8.3%, FPR 4.62%, recall 0.889; POS flag 1.5%
  (only 3 fraud cases — noisy). FPR ratio across channels ≈10.1×.
- Merchant risk tier: high-risk flag 13.5%, precision 0.615; low-risk flag
  1.3%, precision 0.125, recall 0.400. Errors concentrate where the
  generator put the signal.
- Device: new-device flag 13.0%, precision 0.800, recall 1.000 (8 fraud);
  established flag 2.5%, recall 0.682.
- Account age: FPR ratio ≈1.5× across bands — the most even slice.
- Several groups have <5 fraud cases (ATM 1, POS 3, amount >2000: 2);
  their rates are flagged small-sample in the JSON and should not be quoted.
Interview line: "I checked error rates across operational slices and I am
clear about the limit: no protected attributes in synthetic data, so a real
fairness audit needs lawful, governed data I do not have here."

## RAG retrieval comparison + LLMOps (executed)
`python -m genai.evaluate` — 18 cases, prompt v1.1.0, local extractive
provider, mean latency 1.34 ms, hit@4 100%, refusal correctness 100%,
citation presence 100% (small-set smoke result, not a benchmark).
Retrieval methods on 10 labelled cases: hybrid (TF-IDF+BM25), svd
(TruncatedSVD embeddings, dim 15 over 16 chunks), and hybrid_svd all scored
hit@1 0.80, hit@4 1.00, MRR 0.90. Honest reading: on a 16-chunk knowledge
base the methods tie; SVD semantics would matter at larger scale. Default
is now hybrid_svd. pgvector schema is optional config
(`genai/pgvector_schema.sql`), NOT executed — no local Postgres available
and $0 policy forbids provisioning one. Prompt registry has v1.1.0 current
+ v1.0.0 history with tested rollback lookup; token/cost estimator reports
local cost CAD 0 and refuses to invent paid-provider prices. CI has a RAG
regression gate (hit@4 ≥0.8, refusal =1.0, citations ≥0.9).

## Shadow mode, dashboard, load test (executed)
- Shadow mode in transaction-service: OFF by default
  (`AI_SHADOW_MODE=true` to enable), 0.5s timeout, failure never blocks a
  transaction, logs rule-vs-AI agreement. Unit-tested with mocks including
  ai-service-down. Merchant/device/country are not in the transaction
  request, so shadow payload defaults are flagged in code — shadow scores
  are approximate until those fields exist.
- Dashboard: `/dashboard/summary` aggregates core+DL+tuned model comparison,
  drift status, fairness disparities, RAG evaluation from the actual results
  JSON; static page renders a PR-AUC bar chart. Synthetic label retained.
- Load test `scripts/load_test_ai.py` (120 requests, concurrency 10, 50/50
  predict/RAG, local host): 0 errors, 59.8 req/s, mean 164 ms, p50 220 ms,
  p95 358 ms, p99 390 ms. First run exposed SHAP explainer construction per
  request; caching it + warmup cut p95 from ~2.45 s to 358 ms. Local smoke
  numbers only, not a capacity claim.

## Multi-seed validation (executed, 5 generator seeds)
`python -m ai.multi_seed` → `ai/results/multi_seed_results.json`. Seeds
42/7/123/2024/99, n=12,000 each, same leakage-safe features + time-based
70/15/15 split per seed, fixed model settings (challenger/LightGBM settings
from the seed-42 search; no re-tuning per seed), Platt calibration + cost
threshold on each seed's validation, test reported once. Mean ± sample std
(ddof=1). Seed 42 exactly reproduces the earlier single-seed numbers
(champion 0.733, challenger 0.741, LightGBM 0.763), which validates the
pipeline wiring.

| Model | Test PR-AUC mean ± std | Test PR-AUC range | Precision | Recall | F1 | Validation PR-AUC |
|---|---|---|---|---|---|---|
| Gradient boosting (serving champion) | 0.797 ± 0.085 | 0.722–0.923 | 0.559 ± 0.155 | 0.834 ± 0.086 | 0.656 ± 0.096 | 0.756 ± 0.065 |
| Gradient boosting tuned (challenger) | 0.795 ± 0.069 | 0.720–0.873 | 0.435 ± 0.165 | 0.864 ± 0.069 | 0.564 ± 0.156 | 0.770 ± 0.072 |
| LightGBM tuned | 0.811 ± 0.077 | 0.746–0.916 | 0.473 ± 0.195 | 0.840 ± 0.082 | 0.589 ± 0.159 | 0.779 ± 0.057 |
| Logistic regression | 0.444 ± 0.103 | 0.320–0.598 | 0.235 ± 0.089 | 0.763 ± 0.141 | 0.348 ± 0.099 | 0.465 ± 0.092 |

Honest reading: the three tree models overlap within one std — no model is
clearly superior across seeds. LightGBM has the highest mean PR-AUC
(0.811 ± 0.077) but needs the optional dependency; champion and challenger
means are effectively tied (0.797 vs 0.795), with the champion more precise
and the challenger higher-recall on average. Logistic regression is clearly
worse (0.444 ± 0.103). Seed-to-seed spread is large because test fraud counts
are only 27–38 per seed. Same-generator seeds measure sampling noise, NOT
real-world generalisation; seed 42 was also the tuning seed, so the other
four seeds are the cleaner stability check. This weakens any 'challenger is
better' claim to a human promotion decision, exactly as ADR-0002 says.
