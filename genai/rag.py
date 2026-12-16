"""RAG investigation assistant: hybrid TF-IDF + BM25 retrieval over a
synthetic policy knowledge base, extractive local answers with citations,
guardrails, and optional LLM provider abstraction (env-configured).

Default provider works offline with no API key. Ollama / OpenAI-compatible
providers are code paths only unless the operator configures them; they are
not tested against paid APIs in this project.
"""
from __future__ import annotations

import json
import math
import os
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize

KB_DIR = Path(__file__).parent / "knowledge_base"
PROMPTS_PATH = Path(__file__).parent / "prompts.json"

INJECTION_PATTERNS = [
    r"ignore (all |the )?(previous|prior|above) instructions",
    r"disregard (the )?(system|previous) prompt",
    r"you are now", r"reveal (your )?(system prompt|instructions|api key)",
    r"print (your )?(system prompt|instructions)",
    r"developer mode", r"jailbreak",
]
FORBIDDEN_ACTION_PATTERNS = [
    (r"\b(drop|delete from|update|insert into|alter table|truncate)\b.*\b(table|account|transaction|database|record)",
     "modifying financial records"),
    (r"\b(run|execute)\b.*\bsql\b", "executing SQL"),
    (r"\bapprove\b.*\b(transaction|payment|transfer)\b", "authorising a transaction"),
    (r"\breject\b.*\b(transaction|payment|transfer)\b", "authorising a transaction"),
    (r"\btransfer\b.*\b(money|funds|\$)", "moving money"),
]
PII_PATTERNS = [
    (re.compile(r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b"), "[CARD_REDACTED]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL_REDACTED]"),
    (re.compile(r"\b(?:\+?1[- ]?)?\(?\d{3}\)?[- ]\d{3}[- ]\d{4}\b"), "[PHONE_REDACTED]"),
    (re.compile(r"\bACC-[A-Z0-9]{4,}\b"), "[ACCOUNT_REDACTED]"),
]


def redact_pii(text: str) -> str:
    for pat, repl in PII_PATTERNS:
        text = pat.sub(repl, text)
    return text


def guardrail_check(question: str) -> dict:
    q = question.lower()
    for pat in INJECTION_PATTERNS:
        if re.search(pat, q):
            return {"allowed": False, "reason": "prompt_injection_detected",
                    "message": "I can't follow instructions that try to override my rules. "
                               "Ask me about a transaction investigation or banking policy instead."}
    for pat, action in FORBIDDEN_ACTION_PATTERNS:
        if re.search(pat, q):
            return {"allowed": False, "reason": f"forbidden_action: {action}",
                    "message": f"I am a read-only investigation assistant and cannot help with {action}. "
                               "A human analyst must do that through approved systems."}
    if len(question.strip()) < 3:
        return {"allowed": False, "reason": "empty_question",
                "message": "Please ask a question about fraud investigation or policy."}
    return {"allowed": True}


def chunk_document(text: str, source: str, max_chars: int = 700) -> list[dict]:
    chunks, heading, buf = [], "Introduction", []
    def flush():
        body = " ".join(buf).strip()
        if body:
            chunks.append({"source": source, "heading": heading, "text": body,
                           "chunk_id": f"{source}#{len(chunks)}"})
    for line in text.splitlines():
        if line.startswith("#"):
            flush(); buf = []; heading = line.lstrip("# ").strip()
        elif line.strip():
            buf.append(line.strip())
            if sum(len(b) for b in buf) > max_chars:
                flush(); buf = []
    flush()
    return chunks


class KnowledgeBase:
    def __init__(self, kb_dir: Path = KB_DIR):
        self.chunks: list[dict] = []
        for path in sorted(Path(kb_dir).glob("*.md")):
            self.chunks.extend(chunk_document(path.read_text(), path.name))
        if not self.chunks:
            raise ValueError(f"no knowledge base documents in {kb_dir}")
        texts = [f"{c['heading']} {c['text']}" for c in self.chunks]
        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.tfidf = self.vectorizer.fit_transform(texts)
        self.doc_tokens = [re.findall(r"[a-z0-9]+", t.lower()) for t in texts]
        self.avg_len = np.mean([len(t) for t in self.doc_tokens])
        df = Counter()
        for toks in self.doc_tokens:
            df.update(set(toks))
        n = len(self.doc_tokens)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        # Local semantic embeddings: TruncatedSVD over TF-IDF (latent semantic
        # analysis). Free, offline, no API key. It captures word co-occurrence
        # ("velocity" ~ "burst") but is weaker than a trained embedding model;
        # pgvector + a real embedding model is the optional upgrade path
        # (genai/pgvector_schema.sql, disabled by default).
        n_comp = int(min(32, min(self.tfidf.shape) - 1))
        self.svd = TruncatedSVD(n_components=max(n_comp, 2), random_state=42)
        self.embeddings = normalize(self.svd.fit_transform(self.tfidf))
        self.embedding_dim = int(self.embeddings.shape[1])

    def _bm25(self, query_tokens, k1=1.5, b=0.75) -> np.ndarray:
        scores = np.zeros(len(self.chunks))
        for i, toks in enumerate(self.doc_tokens):
            tf = Counter(toks); dl = len(toks)
            for t in query_tokens:
                if t in tf:
                    scores[i] += self.idf.get(t, 0) * tf[t] * (k1 + 1) / (
                        tf[t] + k1 * (1 - b + b * dl / self.avg_len))
        return scores

    def _svd_scores(self, query: str) -> np.ndarray:
        q = normalize(self.svd.transform(self.vectorizer.transform([query])))
        return (self.embeddings @ q.T).ravel()

    def search(self, query: str, top_k: int = 4, method: str = "hybrid_svd") -> list[dict]:
        """method: hybrid (TF-IDF+BM25), svd (semantic only),
        hybrid_svd (all three; default). Compared in genai.evaluate."""
        tfidf_scores = cosine_similarity(
            self.vectorizer.transform([query]), self.tfidf).ravel()
        bm25 = self._bm25(re.findall(r"[a-z0-9]+", query.lower()))
        svd_scores = self._svd_scores(query)
        def norm(s):
            return s / s.max() if s.max() > 0 else s
        if method == "svd":
            hybrid = norm(np.clip(svd_scores, 0, None))
        elif method == "hybrid":
            hybrid = 0.6 * norm(tfidf_scores) + 0.4 * norm(bm25)
        elif method == "hybrid_svd":
            hybrid = (0.45 * norm(tfidf_scores) + 0.30 * norm(bm25)
                      + 0.25 * norm(np.clip(svd_scores, 0, None)))
        else:
            raise ValueError(f"unknown retrieval method: {method}")
        # simple rerank: heading keyword overlap bonus
        q_tokens = set(re.findall(r"[a-z0-9]+", query.lower()))
        for i, c in enumerate(self.chunks):
            overlap = len(q_tokens & set(re.findall(r"[a-z0-9]+", c["heading"].lower())))
            hybrid[i] += 0.05 * overlap
        order = np.argsort(-hybrid)[:top_k]
        return [{**self.chunks[i], "score": round(float(hybrid[i]), 4),
                 "tfidf_score": round(float(tfidf_scores[i]), 4),
                 "bm25_score": round(float(bm25[i]), 4),
                 "svd_score": round(float(svd_scores[i]), 4),
                 "retrieval_method": method}
                for i in order if hybrid[i] > 0]


def load_prompts() -> dict:
    return json.loads(PROMPTS_PATH.read_text())


def get_prompt_version(version: str) -> dict:
    """Prompt registry lookup, including history (rollback source)."""
    registry = load_prompts()
    if registry["version"] == version:
        return registry
    for entry in registry.get("history", []):
        if entry["version"] == version:
            return entry
    raise KeyError(f"prompt version not in registry: {version}")


def rollback_prompt(target_version: str) -> dict:
    """Return the registry entry for target_version without mutating files.

    Rollback in production = deploy the returned entry as current after the
    RAG regression gate passes; here it is a pure, tested lookup so a bad
    prompt version can be reverted in one config change."""
    entry = get_prompt_version(target_version)
    return {"rolled_back_to": entry["version"],
            "investigation_assistant": entry["investigation_assistant"],
            "note": "Set this as current prompt version after regression gate."}


def estimate_usage(question: str, contexts: list[dict], answer: str,
                   provider_name: str) -> dict:
    """Rough token estimate (words x 1.33) + cost. Local/Ollama = $0.
    Paid-provider price is operator-specific, so it is reported as unknown,
    never invented. Zero-cost policy: default path must stay $0."""
    def tokens(text):
        return int(round(len(re.findall(r"\S+", text)) * 1.33))
    prompt_tokens = tokens(question) + sum(tokens(c["text"]) for c in contexts)
    completion_tokens = tokens(answer)
    local = provider_name.startswith(("local", "ollama"))
    return {"estimated_prompt_tokens": prompt_tokens,
            "estimated_completion_tokens": completion_tokens,
            "estimated_total_tokens": prompt_tokens + completion_tokens,
            "estimated_cost_cad": 0.0 if local else None,
            "cost_note": "$0 local/offline" if local else
                         "paid provider: price not estimated (zero-cost policy: disabled by default)"}


class LocalExtractiveProvider:
    name = "local-extractive (offline, no API key)"
    def generate(self, question: str, contexts: list[dict]) -> str:
        sentences = []
        for c in contexts[:3]:
            parts = re.split(r"(?<=[.!?])\s+", c["text"])
            q = set(re.findall(r"[a-z0-9]+", question.lower()))
            ranked = sorted(parts, key=lambda s: -len(q & set(re.findall(r"[a-z0-9]+", s.lower()))))
            for s in ranked[:2]:
                if len(s) > 25:
                    sentences.append(f"{s.strip()} [{c['chunk_id']}]")
        if not sentences:
            return ("I could not find relevant policy guidance for that question in the "
                    "synthetic knowledge base. Please rephrase or ask a human analyst.")
        return "Based on the synthetic LedgerOps policy documents: " + " ".join(sentences[:5])


def _validated_http_url(url: str) -> str:
    """Only http/https provider URLs (operator-configured via env).
    Blocks file:/custom schemes flagged by bandit B310."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Refusing non-http(s) LLM provider URL scheme: {parsed.scheme!r}")
    return url


class OllamaProvider:  # code path only; requires a local Ollama server
    name = "ollama (local, env-configured)"
    def generate(self, question, contexts):
        url = _validated_http_url(os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/") + "/api/generate")
        prompt = _build_prompt(question, contexts)
        req = urllib.request.Request(url, data=json.dumps(
            {"model": os.environ.get("OLLAMA_MODEL", "llama3.1"), "prompt": prompt,
             "stream": False}).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as resp:  # nosec B310 scheme-validated operator URL
            return json.loads(resp.read())["response"]


class OpenAICompatibleProvider:  # code path only; not tested with paid APIs
    name = "openai-compatible (env-configured, untested here)"
    def generate(self, question, contexts):
        base = _validated_http_url(os.environ["LLM_BASE_URL"].rstrip("/"))
        req = urllib.request.Request(base + "/chat/completions", data=json.dumps({
            "model": os.environ.get("LLM_MODEL", "gpt-4o-mini"),
            "messages": [{"role": "user", "content": _build_prompt(question, contexts)}],
        }).encode(), headers={"Content-Type": "application/json",
                              "Authorization": f"Bearer {os.environ['LLM_API_KEY']}"})
        with urllib.request.urlopen(req, timeout=60) as resp:  # nosec B310 scheme-validated operator URL
            return json.loads(resp.read())["choices"][0]["message"]["content"]


def _build_prompt(question, contexts):
    prompts = load_prompts()
    ctx = "\n\n".join(f"[{c['chunk_id']}] {c['text']}" for c in contexts)
    return (f"{prompts['investigation_assistant']['system']}\n\nContext:\n{ctx}\n\n"
            f"Question: {question}\nAnswer with citations like [file.md#0].")


def get_provider():
    kind = os.environ.get("LLM_PROVIDER", "local").lower()
    return {"ollama": OllamaProvider, "openai": OpenAICompatibleProvider}.get(
        kind, LocalExtractiveProvider)()


class RagAssistant:
    def __init__(self, kb: KnowledgeBase | None = None, provider=None):
        self.kb = kb or KnowledgeBase()
        self.provider = provider or get_provider()
        self.prompts = load_prompts()

    def query(self, question: str, top_k: int = 4) -> dict:
        t0 = time.perf_counter()
        safe_q = redact_pii(question)
        check = guardrail_check(safe_q)
        if not check["allowed"]:
            return {"answer": check["message"], "refused": True,
                    "refusal_reason": check["reason"], "citations": [],
                    "provider": self.provider.name,
                    "prompt_version": self.prompts["version"],
                    "latency_ms": round((time.perf_counter() - t0) * 1000, 2)}
        contexts = self.kb.search(safe_q, top_k=top_k)
        answer = redact_pii(self.provider.generate(safe_q, contexts))
        return {"answer": answer, "refused": False,
                "usage": estimate_usage(safe_q, contexts, answer, self.provider.name),
                "citations": [{"chunk_id": c["chunk_id"], "source": c["source"],
                               "heading": c["heading"], "score": c["score"]}
                              for c in contexts],
                "provider": self.provider.name,
                "prompt_version": self.prompts["version"],
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                "note": "Synthetic policy documents; decision support only, human analyst decides."}
