# PROGRESS — LedgerOps AI

Status key: **Implemented+tested** / Partial / Planned. Nothing here is claimed
complete unless code ran and tests passed. Local branch `feature/ai-platform`;
nothing pushed, merged, or provisioned. Docker was not available on the build
host, so compose/k8s YAML was parse-validated but images were not built here.

## Interview-priority core
1. Data analysis + feature engineering — **Implemented+tested** (`ai/data.py`, EDA JSON, notebook 01)
2. Rule-based vs ML fraud detection — **Implemented+tested** (rule replica vs ML models)
3. Training, evaluation, optimisation — **Implemented+tested** (class weighting, validation
   threshold by business cost, Platt calibration, seeded randomized hyperparameter
   search in `ai/advanced_ml.py`)
4. Explainable AI with SHAP — **Implemented+tested** (SHAP TreeExplainer executed for
   champion and challenger; permutation importance cross-check; explainer cached
   after load test exposed per-request construction cost)
5. GenAI/RAG investigation assistant — **Implemented+tested** (hybrid TF-IDF+BM25+SVD
   embeddings, citations, guardrails, 18-case evaluation with retrieval-method
   comparison; offline extractive default; Ollama/OpenAI-compatible code paths
   present but NOT tested against live/paid APIs; pgvector schema optional/unexecuted)
6. MLflow tracking + deployment — **Implemented+tested** (MLflow executed to local SQLite;
   FastAPI service + Dockerfile + compose profile + k8s manifest; image build not run — no Docker)
7. Integration with existing microservices — **Implemented+tested (shadow mode)**:
   transaction-service optionally calls ai-service when `AI_SHADOW_MODE=true`
   (off by default, 0.5s timeout, failure never blocks, logs rule-vs-AI agreement;
   mock-tested incl. ai-service-down). AI does not affect transaction outcomes.

## Champion-challenger state
- Serving champion: gradient boosting, test PR-AUC 0.733 (unchanged).
- Challenger: tuned gradient boosting `ledgerops-ai-1.1.0-candidate`,
  validation PR-AUC 0.746, test PR-AUC 0.741, calibrated + SHAP executed,
  registered as candidate with promotion recommendation. **Not auto-promoted**
  — needs Sai's approval as named approver.
- Tuned LightGBM best test PR-AUC 0.763 but validation 0.728; not selected
  (selecting on test would be peeking).
- Multi-seed validation (5 seeds, `ai/multi_seed.py`): test PR-AUC mean±std
  champion 0.797±0.085, challenger 0.795±0.069, LightGBM 0.811±0.077,
  logistic 0.444±0.103. Tree models overlap within one std — no clear
  winner; promotion remains Sai's human decision.

## 18 phases
| # | Phase | Status |
|---|---|---|
| 1 | Repository assessment | Implemented (docs/REPOSITORY_ASSESSMENT.md, baseline tests run) |
| 2 | Architecture/system design | Implemented (assessment + ARCHITECTURE_AI + shadow design + 5 ADRs in docs/adr/) |
| 3 | Dataset + data science | Implemented+tested (synthetic; PaySim/Kaggle comparison planned) |
| 4 | Baseline ML | Implemented+tested (logistic regression, decision tree, rule baseline) |
| 5 | Advanced ML + optimisation | Implemented+tested (RF/GB/SVM/isolation/KMeans/XGBoost/LightGBM + seeded randomized search 13–17 trials/model, calibration, SHAP, champion-challenger registry recommendation without auto-promotion) |
| 6 | Deep learning | Implemented+tested (NumPy MLP+autoencoder from scratch AND PyTorch CPU MLP+autoencoder; DL did not beat GB; LSTM/Transformer planned) |
| 7 | Explainable + responsible AI | Implemented+tested (SHAP champion+challenger, model/data cards, human-in-loop, operational fairness slices executed; protected-group audit planned — no such data) |
| 8 | AI microservices | Implemented+tested (FastAPI ai-service, batch, explain, metrics, degraded mode, dashboard summary) |
| 9 | GenAI + RAG | Implemented+tested (TF-IDF+BM25+SVD hybrid, method comparison tied on 16 chunks; pgvector schema optional/unexecuted, trained embeddings planned) |
| 10 | GenAI evaluation + security | Implemented+tested (18-case eval, hit@1/hit@4/MRR per method, injection/PII/refusal tests, CI regression gate) |
| 11 | MLOps + LLMOps | Partial (MLflow executed, registry + promotion gate + challenger recommendation, drift PSI/KS, prompt registry v1.1.0 + rollback test, token/cost estimator local=$0, RAG CI gate; DVC/Evidently/Langfuse planned) |
| 12 | Frontend/dashboards | Partial (dashboard with PR-AUC chart, drift/fairness/RAG panels from actual results JSON; full multi-view app planned) |
| 13 | Infrastructure/deployment | Partial (compose profile, k8s manifest, env example, pgvector schema disabled; Terraform/GCP unchanged, nothing provisioned, Docker build unverified) |
| 14 | CI/CD + DevSecOps | Partial (ai-ci tests + RAG regression gate + secret-scan job; pip-audit clean; bandit 0 high/0 medium; credential removed from worktree, still in history; lint/Gitleaks planned) |
| 15 | Observability + SRE | Partial (AI metrics: predictions by band, inference/RAG latency, RAG outcome, HTTP errors, model-loaded + drift gauges; AI Prometheus recording/alert rules + Grafana ai-dashboard.json parse-validated, scrape job added; load test p95 358ms local; live Prometheus/Grafana deployment not executed — no Docker/k8s host) |
| 16 | Comprehensive testing | Partial (43 tests pass: 20 ai + 11 ai-service incl. API contract + metrics-label tests + 4 fraud + 8 transaction incl. shadow payload contract; account-service has no tests; e2e + load script executed; full load/e2e against deployed stack planned) |
| 17 | Research reports + docs | Implemented (research/TECHNICAL_REPORT.md RQ1–RQ9 + multi-seed update, EXPERIMENT_RESULTS, learning lessons for all 24 topics with honest partial/planned marks, interview prep, demo) |
| 18 | Final integration + demo | Partial (DEMO.md + shadow mode + dashboard; challenger promotion + Docker verification pending Sai/Docker host) |

## Security + zero-cost (2026-12-16)
- $0 CAD policy enforced: no paid APIs/cloud/GPU/trials, no terraform apply,
  core offline/no keys, cloud config optional+disabled, workflows test/scan only.
- Plaintext dev Postgres password removed from working tree; still in git history.
  Rotation + history decision needed from Sai before push.
- Full detail: SECURITY_AND_COST_ASSESSMENT.md (pre-push checklist inside).

## Remaining / next (all $0/local, after Sai review)
Challenger promotion decision (Sai approval; multi-seed shows no clear
winner), PaySim replication, LSTM/sequence model, trained embeddings +
executed pgvector (needs local Postgres), protected-group fairness under
governance, Docker image build + live Prometheus/Grafana verification
(needs Docker/k8s host), DVC/Evidently/Langfuse evaluation, full multi-view
frontend.

## Blockers / honest notes
- No Docker/Postgres on build host: image builds, compose-up, pgvector not executed.
- No paid APIs used; LLM providers beyond local extractive are untested code paths.
- Synthetic data only: metrics prove the pipeline, not real fraud performance.
- Test fraud counts are small (27–38/seed); slice/threshold estimates are noisy.
