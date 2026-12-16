# Build context is the repo root (see docker-compose.yml) so the ai/ and
# genai/ packages can be copied alongside the service.
FROM python:3.12-slim@sha256:78387bc3881b8273120a12ebe6c1ab22b018ccc2c9adf565ae1ac9b536e184ea
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app:/app/services/ai-service
RUN groupadd --system appuser && useradd --system --gid appuser --create-home appuser
COPY services/ai-service/requirements.txt .
RUN pip install --no-cache-dir --no-compile -r requirements.txt
COPY ai ./ai
COPY genai ./genai
COPY services/ai-service/app ./services/ai-service/app
RUN mkdir -p ai/artifacts ai/results mlops && chown -R appuser:appuser /app
USER appuser
EXPOSE 8004
HEALTHCHECK --interval=10s --timeout=3s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8004/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004"]
