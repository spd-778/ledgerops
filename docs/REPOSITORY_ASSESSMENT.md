# Repository Assessment — LedgerOps (before AI core, branch feature/ai-platform from 4b06c43)

## Existing architecture (read from code, not assumed)
| Service | Port | Stack | Endpoints |
|---|---|---|---|
| account-service | 8001 | FastAPI + SQLAlchemy | GET /health, POST /accounts, GET /accounts/{id}, GET /accounts/{id}/balance |
| transaction-service | 8002 | FastAPI + SQLAlchemy + requests + Prometheus | GET /health, POST /transactions, GET /transactions/{id}, GET /audit/transactions/{id}, GET /metrics |
| fraud-service | 8003 | FastAPI + Prometheus | GET /health, GET /metrics, POST /fraud/check |
| postgres | 5432 | postgres:16 | shared DB |

- Schemas: `accounts` (account_id PK, customer_id, currency, balance Numeric(18,2), status, created_at),
  `transactions` (transaction_id unique, idempotency_key unique, from/to, currency, amount, status),
  `audit_events` (transaction_id, event_type/status, actor, reason). Account and transaction services
  each define their own `Account` model against the same table.
- Transaction flow: idempotency check → row-lock both accounts (`with_for_update`) → status/currency/
  funds checks → fraud-service call (3s timeout) → balance update + audit events in one DB transaction.
- Rule-based fraud: amount >= 10000 REJECTED/100, >= 5000 REJECTED/70, >= 2000 REVIEW/40, else APPROVED/0.
  Amount is the only signal.
- Infra: docker-compose (healthchecks, `no-new-privileges`, CPU/memory limits), k8s manifests
  (deployments x2 replicas, HPA, PDB, network policy, Prometheus/Grafana), Terraform modules for
  GCP (GKE, Cloud SQL-style network/IAM/artifact registry), SRE runbooks in `sre/`.
- CI/CD: GitHub Actions tests transaction + fraud services, builds 3 images, Trivy scan
  (CRITICAL/HIGH, exit 1), publishes to GHCR on master only. Account service has an empty test file
  and is not tested in CI. No frontend existed.
- Baseline tests run 2026-12-16 in a local venv: fraud-service **4 passed**, transaction-service
  **5 passed** (after installing psycopg2-binary, which its requirements already list).

## Gaps and security limitations found
1. **Plaintext dev credential in repo**: a development database password is hard-coded as a default
   in account-service `database.py`, in k8s deployment env values, and in `k8s/secret.yaml`
   (value not reproduced here). Rotate it and move to real secrets before any real deployment.
2. **No authentication/authorisation** on any API; anyone who can reach a service can create accounts
   and move money between them.
3. **No DB migrations**: `Base.metadata.create_all` at startup; schema changes have no upgrade path.
4. **Duplicated Account model** across two services can drift.
5. `datetime.utcnow` (naive, deprecated) for timestamps.
6. Unpinned Python dependencies in existing services (`fastapi`, `sqlalchemy`, ... with no versions).
7. Fraud decision is amount-only and synchronous: if fraud-service is down, transactions fail 503
   (safe, but no degraded path); REVIEW (40) is treated the same as APPROVED by transaction-service.
8. No rate limiting, request-size limits, or CORS policy (acceptable for a local demo, not production).

## What the AI core added (this branch)
See PROGRESS.md. Existing services, compose default stack, and CI were not broken: the AI service
runs under a compose profile (`ai`), with its own CI workflow, and the model only advises —
it is not wired into the transaction path, so banking behaviour is unchanged.
