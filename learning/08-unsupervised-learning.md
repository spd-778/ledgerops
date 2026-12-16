# 8. Unsupervised Learning
Status: **Implemented**
**Concept in simple words:** No labels: find structure. Clustering groups similar accounts; anomaly detection flags unusual transactions.
**LedgerOps connection:** Isolation Forest (test PR-AUC 0.383), KMeans account segments (k=4), autoencoders (0.368) — all weaker than supervised GB (0.733) here.
**Exercise:** Run the isolation-forest section of training; explain why it cannot beat a labelled model when labels exist.
**Interview Q1:** When is unsupervised useful in fraud? (New patterns, few labels.)
**Interview Q2:** KMeans vs DBSCAN in one line each?
