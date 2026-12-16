# ADR-0005: Zero-cost, no-cloud development policy
Status: Accepted (2026-12-16, Sai's instruction)
## Context
Additional project budget is $0 CAD. Cloud (GKE, Cloud SQL, GPU), paid LLM
APIs and hosted MLOps would cost money and are not needed to demonstrate
AI Scientist skills for the CIBC TLAP interview.
## Decision
Local open-source only: Python/scikit-learn/SHAP/MLflow local, PyTorch CPU,
Ollama/local RAG, Docker Compose profile + k8s manifests as config only.
No terraform apply, no GCP/AWS/Azure deployment, no paid trials/keys; core
works offline; GitHub Actions test/scan only, no cloud deploy steps.
## Consequences
+ $0 additional cost; reproducible on a laptop; no billing surprises.
− Docker image builds, pgvector and cloud deployment are unverified here
(no Docker/Postgres on build host) and must be labelled as such, not claimed.
