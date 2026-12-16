# Security and Cost Assessment — LedgerOps AI (pre-push)

Date: 2026-12-16. Branch: `feature/ai-platform` (local only, **nothing pushed**).
Policy enforced: **$0 CAD additional budget** — no paid APIs, cloud, GPU,
trials or credits; no `terraform apply`; no GCP/AWS/Azure deployment;
core works offline with no API keys; cloud configs optional/disabled.

## 1. Credential finding (values never reproduced)

One reused, clearly dev-labelled local Postgres password was found in the
working tree and in git history (present since commit `210749c`). No AWS,
GitHub or OpenAI keys, private keys, or JWTs were found. Locations fixed:

| Location | Type | Fix |
|---|---|---|
| `k8s/secret.yaml` | tracked Secret with literal password | deleted from branch; replaced by `k8s/secret.example.yaml` (placeholder only); real `k8s/secret.yaml` gitignored; create locally with `kubectl create secret` |
| `k8s/account-service.yaml`, `k8s/transaction-service.yaml` | password inside inline `DATABASE_URL` | password now from `secretKeyRef` (`ledgerops-secrets/POSTGRES_PASSWORD`); `DATABASE_URL` composed with `$(POSTGRES_PASSWORD)` dependent-env expansion |
| `k8s/kustomization.yaml` | included `secret.yaml` | removed; note explains local secret creation |
| `services/account-service/app/database.py` | hard-coded fallback `DATABASE_URL` with password | now requires `DATABASE_URL` env, clear `RuntimeError` if missing (verified) |
| `services/transaction-service/tests/conftest.py` | password in test `DATABASE_URL` | `sqlite://` in-memory; tests never touch a real DB, no credential at all |
| `.github/workflows/ci-cd.yml` | password in CI `DATABASE_URL` | `sqlite://` (tests only, ephemeral, no credential) |
| `README.md` (3 places) | password in example `DATABASE_URL` | `${POSTGRES_PASSWORD}` placeholder |

Already safe and left as-is: `docker-compose.yml` and `.env.example` use
`${POSTGRES_PASSWORD}` / placeholder values only.

### History and rotation — read this before pushing
Removing the value from the current files does **not** remove it from git
history. A history scan (below) still finds it in old blobs.
- If that password was **only ever** a local dev password for a throwaway
  local Postgres, risk is low — but change your local password anyway and
  do not reuse it anywhere.
- If it was **ever** used on a cloud database, shared environment, or any
  real system: **rotate/revoke it now**. Treat it as public.
- Rewriting git history to purge it is **not** done here and must not be
  done without Sai's explicit approval (it rewrites every commit hash and
  needs a force-push). It is also not a substitute for rotation.

## 2. Scans actually run (2026-12-16, local venv)

### Secret scan — `scripts/secret_scan.py` (new, stdlib only, redacted)
Word-boundary patterns (avoids `risk-` → `sk-` false positives); placeholders
(`${VAR}`, `$(VAR)`, `<...>`, `change-me`, `$VAR`) allowed.
- Working tree: `python3 scripts/secret_scan.py` →
  **126 files scanned, 11 placeholders ignored, 0 findings, exit 0**
  (final run 2026-12-16 after deep-learning additions; re-run before push).
- Git history: `python3 scripts/secret_scan.py --history` →
  144 blobs scanned, **24 findings across old versions** of:
  `README.md`, `k8s/secret.yaml`, `k8s/account-service.yaml`,
  `k8s/transaction-service.yaml`, `services/account-service/app/database.py`,
  `services/transaction-service/tests/conftest.py`,
  `.github/workflows/ci-cd.yml`, `docker-compose.yml` (old blob).
  All are the same dev password described above. No other secret types.
- Wired into `.github/workflows/ai-ci.yml` as a `secret-scan` job
  (checkout + scan only; no deploy, no cloud, `contents: read`).

### Dependency audit — `pip-audit -r <file>` for every requirements file
| File | Result |
|---|---|
| `ai/requirements.txt` | No known vulnerabilities |
| `ai/requirements-dev.txt` | was: pytest 8.4.2 `PYSEC-2026-1845` (fixed in 9.0.3) → **pin bumped to `pytest>=9.0.3,<10`, venv upgraded to pytest 9.2.0, re-audit clean** |
| `ai/requirements-deep-learning.txt` (new, optional) | No known vulnerabilities |
| `services/account-service/requirements.txt` | clean (pytest also pinned `>=9.0.3,<10`) |
| `services/ai-service/requirements.txt` | clean |
| `services/fraud-service/requirements.txt` + `-dev` | clean (dev pytest pinned `>=9.0.3,<10`) |
| `services/transaction-service/requirements.txt` + `-dev` | clean (dev pytest pinned `>=9.0.3,<10`) |

### Static analysis — `bandit -r ai genai services/ai-service`
Before: 0 high, **4 medium**, 44 low (1185 LOC incl. tests).
The 4 medium, all fixed:
1. `B310` ×2 `genai/rag.py` — `urllib.request.urlopen` on env-configured
   provider URLs. Fix: `_validated_http_url()` rejects any scheme except
   http/https before the call; URL is operator env config, never user
   input. Justified `# nosec B310` on the call line.
2. `B301` ×2 `services/ai-service/app/main.py` — `pickle.load` of the model
   artifact. Fix: `ai/train.py` writes a SHA-256 sidecar
   (`model.pkl.sha256`); the service verifies the hash and refuses to
   unpickle a missing/tampered artifact (falls back to retrain or
   rule-based degraded mode). Justified `# nosec B301`.
After fixes (and deep-learning additions): **0 high, 0 medium, 53 low.** The lows are mostly `B101` asserts in
tests/data guards and `B403` pickle-import notices — accepted for a local
teaching project; asserts are not used for security decisions.

### .gitignore verification
Strengthened: `.env*` (except `.env.example`), `k8s/secret.yaml`, `*.pem`,
`*.key`, `*credentials*`, datasets (`*.csv` except the 20-row synthetic
sample, `*.parquet`), model binaries (`*.pkl/*.joblib/*.onnx/*.pt/*.pth`),
`mlruns/`, `*.db`. Verified with `git check-ignore -v --no-index` on
representative paths (all ignored; `.env.example`, `k8s/secret.example.yaml`
and the sample CSV correctly not ignored) and `git status` shows no
artifacts/datasets/credentials as untracked.

### Workflow / cloud check
- Neither workflow contains `terraform apply`, `gcloud`, AWS/Azure deploy,
  or `kubectl apply` steps (grep-verified).
- `ai-ci.yml`: tests + RAG eval + secret scan only, `contents: read`.
- Existing `ci-cd.yml` note for Sai: on push to `master` it publishes
  container images to GHCR (`packages: write`). This repo is public, so
  standard GitHub-hosted runners are free for public repos, but Sai should
  know a master push triggers image builds/publishing. It does not deploy
  to any cloud.
- Terraform (`terraform/`, GCP/GKE modules) is untouched and disabled by
  default: nothing runs it, no state, no apply. It stays as optional
  reference config only under the $0 policy.
- Docker Compose: AI service is behind the `ai` profile (off by default);
  `LLM_PROVIDER` defaults to `local` (offline extractive, no key).
  Ollama (local) and OpenAI-compatible providers are opt-in via env only
  and were **not** tested against any paid API. `.env.example` holds
  placeholders only.

## 3. Zero-cost assessment ($0 CAD additional)

| Component | Cost as built | Notes |
|---|---|---|
| Python, NumPy, Pandas, scikit-learn, SHAP, MLflow (local SQLite) | $0 | open source, local |
| XGBoost, LightGBM (optional req) | $0 | open source, CPU |
| PyTorch CPU (optional req) | $0 | free CPU wheel; large download only |
| RAG (TF-IDF+BM25, local extractive / Ollama) | $0 | no API key needed for core |
| PostgreSQL, Docker Compose, k8s manifests, Prometheus/Grafana config | $0 local | personal/local use |
| GitHub repo + Actions (public repo) | $0 within free public-repo usage | workflows are test/scan/build only; no cloud deploy; watch usage if repo becomes private (free minutes then limited) |
| GKE / Cloud SQL / cloud GPU / OpenAI / Gemini / hosted MLflow-Langfuse | **not used, disabled** | would cost money; Terraform present as config only, never applied |

Excluded, as Sai noted: existing Muse subscription/usage, electricity,
internet. This assessment cannot confirm Muse's own charges or limits —
check your Muse plan/usage separately; nothing in this project itself
starts a paid service, trial, or billing.

## 4. Residual risks (honest list)
- Old dev password remains in git history until/unless Sai approves a
  history rewrite; rotation is the real fix if it was ever used beyond
  local dev.
- No authentication/authorisation on the microservice APIs (pre-existing;
  fine for local demo, not for any shared deployment).
- Docker images were not built in this environment (no Docker on host);
  compose/k8s YAML is parse-validated only.
- Model artifact is pickle: now hash-verified and self-trained locally,
  but never load artifacts from untrusted sources.
- Synthetic data only; metrics are not real-world fraud performance.

## 5. Pre-push checklist (Sai approval required)
- [ ] Sai confirms whether the old dev password was ever used beyond local
      dev; rotate it if yes (and change local password regardless).
- [ ] Decide: accept history as-is, or explicitly approve history rewrite
      + force-push (not recommended without rotation first).
- [ ] Re-run `python3 scripts/secret_scan.py` (expect 0 findings).
- [ ] Review `git status` / diff; confirm no `.env`, datasets, model
      binaries, or `k8s/secret.yaml` are included.
- [ ] Confirm GitHub App access is restricted to the `ledgerops` repo only.
- [ ] Sai approves push of `feature/ai-platform` (no merge, no master push).

## Update — remaining-phases run (2026-12-16, still $0, nothing pushed)
- New code: hyperparameter search, fairness slices, SVD RAG + prompt
  rollback + token/cost estimator, shadow mode (off by default), dashboard
  summary, load test. No new external services, API keys, or paid resources;
  pgvector schema is optional config, unexecuted (no local Postgres).
- Secret scan (worktree): 143 files, 0 findings. History caveat unchanged:
  old dev password still in git history; rotation/history decision still
  Sai's before any push. No history rewrite performed.
- pip-audit `ai/requirements-dev.txt` + `ai/requirements-deep-learning.txt`:
  no known vulnerabilities. No requirements files changed this run.
- YAML parse-validated: docker-compose, all k8s manifests, both workflows.
- Tests: 22 ai+ai-service, 4 fraud, 8 transaction (incl. shadow failure
  tests) passed. Load test local only (120 req, 0 errors, p95 358 ms).
- Registry: serving champion unchanged; tuned challenger registered as
  candidate only, `champion_version` still null, no auto-promotion.

## Final polish update (2026-12-16, still $0, nothing pushed)
- Multi-seed validation, AI observability rules/dashboard, API contract
  tests, ADRs, and all 24 learning lessons added. No new external services,
  API keys, paid resources, or requirements changes (pip-audit not re-run;
  previous clean result stands for unchanged requirements).
- Secret scan (worktree): 173 files scanned, 13 placeholders ignored,
  **0 findings**. History caveat unchanged: old dev password still in git
  history; rotation/history decision remains Sai's before any push.
- YAML parse-validated: 22 files (k8s + workflows + compose). JSON
  parse-validated: 13 files (dashboards, results, registry, prompts).
- Tests, run separately: ai 20 passed, ai-service 11 passed (incl. contract
  + metrics-label tests), fraud-service 4 passed, transaction-service
  8 passed; account-service has no tests. Total 43 passed.
- Pre-push checklist above is unchanged and still requires Sai's decisions
  (password rotation/history, GitHub App scope, push approval). Nothing in
  this run pushes, merges, deploys, or spends anything.
