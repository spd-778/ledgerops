# 19. MLOps
Status: **Implemented locally; DVC/Evidently planned**
**Concept in simple words:** MLOps = versioned data/models, experiment tracking, approval gates, drift monitoring, rollback. Retraining never auto-promotes.
**LedgerOps connection:** MLflow local SQLite, registry candidate→approver gate, PSI/KS drift, challenger recommendation without promotion. DVC/Evidently are planned, not used.
**Exercise:** Trace one model version in `mlops/registry.json`: what would you check before approving promotion?
**Interview Q1:** Champion-challenger in one minute?
**Interview Q2:** Data drift vs concept drift?
