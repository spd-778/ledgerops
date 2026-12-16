# 9. Model Evaluation
Status: **Implemented**
**Concept in simple words:** Judge models on unseen data with metrics matching the business cost. For rare fraud: precision, recall, PR-AUC, confusion matrix — not accuracy.
**LedgerOps connection:** `ai/modeling.py:metrics_at`; threshold by FP CAD 25 / FN CAD 500 cost on validation; multi-seed mean±std in `ai/multi_seed.py`.
**Exercise:** From EXPERIMENT_RESULTS.md, say what precision 0.434 and recall 0.767 mean in plain words.
**Interview Q1:** Precision vs recall trade-off in fraud?
**Interview Q2:** Why PR-AUC over ROC-AUC for rare events?
