# Run LedgerOps AI locally on a Mac ($0, no API keys)

Prerequisites: Python 3.12 (`python3 --version`), Git. Docker Desktop is optional
and only needed for the full microservices stack. No cloud account, no GPU,
no OpenAI/Gemini key. The GenAI assistant defaults to a local offline provider;
Ollama is optional.

## 1. Clone and check out the branch

```bash
git clone https://github.com/spd-778/ledgerops.git
cd ledgerops
git checkout feature/ai-platform
```

## 2. Create a virtual environment and install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r ai/requirements-dev.txt
# Optional, only for PyTorch/XGBoost/LightGBM experiments (CPU, free):
pip install -r ai/requirements-deep-learning.txt --index-url https://download.pytorch.org/whl/cpu --extra-index-url https://pypi.org/simple
```

## 3. Train, evaluate, check drift (synthetic data, seeded)

```bash
python -m ai.train --mlflow
python -m ai.drift
python -m genai.evaluate
```

Expected: model comparison table in `EXPERIMENT_RESULTS.md` is reproduced
(seed 42), MLflow runs are stored locally (gitignored), RAG evaluation prints
retrieval/refusal/citation results.

## 4. Run the tests

```bash
python -m pytest ai/tests services/ai-service/tests -q
(cd services/fraud-service && python -m pytest tests -q)
(cd services/transaction-service && python -m pytest tests -q)
python3 scripts/secret_scan.py
```

## 5. Start the AI service and dashboard

```bash
PYTHONPATH=.:services/ai-service uvicorn app.main:app --port 8004
```

Open http://127.0.0.1:8004/ for the dashboard and
http://127.0.0.1:8004/docs for Swagger. Try `POST /predict`,
`POST /explain`, `POST /rag/query`, and `POST /investigate` from Swagger.

## 6. Optional: full stack with Docker Compose

```bash
cp .env.example .env   # edit .env locally; never commit it
docker compose --profile ai up --build
```

The `ai` profile is off by default. Set a fresh local `POSTGRES_PASSWORD`
in `.env` — the old dev password that was in Git history must be treated as
exposed and never reused (see `SECURITY_AND_COST_ASSESSMENT.md`).

## Limitations

Synthetic data only; metrics are not real-world fraud performance. Docker
images, live Prometheus/Grafana, pgvector, and Ollama/OpenAI-compatible
providers were not runtime-verified in the build environment. API
authentication is not implemented. See `PROGRESS.md` for the full
implemented/partial/planned list.
