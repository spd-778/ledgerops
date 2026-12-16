# 13. Explainable AI
Status: **Implemented**
**Concept in simple words:** A score without reasons cannot be trusted or investigated. SHAP assigns each feature a contribution to one prediction (local) and overall importance (global).
**LedgerOps connection:** SHAP TreeExplainer for champion+challenger; API returns top factors per transaction; permutation importance cross-checks.
**Exercise:** Call `/predict` on the risky demo transaction; explain the top SHAP factor in one sentence.
**Interview Q1:** SHAP vs feature importance?
**Interview Q2:** Does an explanation prove why the customer acted? (No — it explains the model.)
