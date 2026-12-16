# 24. Production AI Deployment
Status: **Partial — manifests/config; Docker build + cloud deploy not executed ($0 policy)**
**Concept in simple words:** Deployment = container, probes, resource limits, metrics/alerts, rollback, and a fallback when the model service dies.
**LedgerOps connection:** FastAPI + Dockerfile + compose `ai` profile + k8s manifest + Prometheus rules/Grafana dashboard JSON. Images were NOT built here (no Docker) and nothing was deployed to cloud — say so honestly.
**Exercise:** List what you would verify on a Docker host before claiming deployment works.
**Interview Q1:** Readiness vs liveness probe?
**Interview Q2:** How do you roll back a bad model?
