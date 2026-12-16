# AI Core Architecture
```
Transaction (demo/API) -> ai-service /predict
  features_from_single (pre-transaction only) -> gradient-boosting champion
  -> Platt calibration -> risk band + SHAP top features + audit id
Analyst question -> ai-service /rag/query
  guardrails (injection/PII/refusal) -> hybrid TF-IDF+BM25 retrieval over
  synthetic policy KB -> extractive cited answer (offline default)
Training: ai.data generator -> time split -> ai.modeling comparison ->
  MLflow (optional) + mlops/registry.json candidate -> human promotion gate
Fallback: model missing -> existing rule thresholds (degraded mode, tested)
```
Existing account/transaction/fraud services are unchanged; ai-service is additive
(compose profile `ai`, port 8004). Shadow-mode wiring into transaction-service is planned.
