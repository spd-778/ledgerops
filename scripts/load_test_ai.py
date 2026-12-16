"""Lightweight local load test for ai-service (stdlib only, $0).

Starts uvicorn on a local port, waits for /health, fires concurrent
/predict and /rag/query requests, reports p50/p95/p99 latency and error
rate, writes ai/results/load_test.json, and shuts the server down.

Run from repo root:  python scripts/load_test_ai.py [--requests 120]
This measures this laptop/VM only. It is a smoke load test, not a
production capacity claim.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 8765
PREDICT_BODY = {"amount": 8500, "balance_before": 9000, "hour": 2,
                "country": "NG", "channel": "online",
                "merchant_category": "crypto", "device_age_days": 0,
                "past_median_amount": 80, "txn_count_1h_past": 4,
                "txn_count_24h_past": 9}
RAG_BODY = {"question": "What investigation steps should the analyst take?"}


def _post(path, body):
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}{path}", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp.read()
            return resp.status, (time.perf_counter() - t0) * 1000
    except Exception:
        return 0, (time.perf_counter() - t0) * 1000


def _percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(round(pct / 100 * (len(ordered) - 1))))
    return round(ordered[idx], 2)


def run(requests=120, concurrency=10):
    env = {**os.environ, "PYTHONPATH": f"{ROOT}:{ROOT / 'services/ai-service'}"}
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app",
         "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(
                        f"http://127.0.0.1:{PORT}/health", timeout=2) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("ai-service did not become healthy in 60s")

        _post("/predict", PREDICT_BODY)  # warmup: build SHAP explainer cache
        _post("/rag/query", RAG_BODY)
        jobs = [("/predict", PREDICT_BODY) if i % 2 == 0 else ("/rag/query", RAG_BODY)
                for i in range(requests)]
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            results = list(pool.map(lambda j: _post(*j), jobs))
        wall = time.perf_counter() - t0
        lat = [ms for _, ms in results]
        errors = sum(1 for status, _ in results if status != 200)
        summary = {
            "requests": requests, "concurrency": concurrency,
            "mix": "50% /predict, 50% /rag/query",
            "errors": errors, "error_rate": errors / requests,
            "wall_seconds": round(wall, 3),
            "throughput_req_per_sec": round(requests / wall, 2),
            "latency_ms": {"mean": round(statistics.mean(lat), 2),
                           "p50": _percentile(lat, 50),
                           "p95": _percentile(lat, 95),
                           "p99": _percentile(lat, 99),
                           "max": round(max(lat), 2)},
            "note": "Local smoke load test on the build host; synthetic data; "
                    "not a production capacity claim.",
        }
        out = ROOT / "ai/results/load_test.json"
        out.write_text(json.dumps(summary, indent=2) + "\n")
        print(json.dumps(summary, indent=2))
        return summary
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", type=int, default=120)
    ap.add_argument("--concurrency", type=int, default=10)
    args = ap.parse_args()
    run(requests=args.requests, concurrency=args.concurrency)
