-- OPTIONAL / DISABLED BY DEFAULT — not executed in this project.
-- Zero-cost policy: nothing here provisions a database. No local Postgres
-- was available on the build host, so this schema is unexecuted config,
-- kept so the upgrade path is concrete. To try it yourself, free and local:
--   docker run -e POSTGRES_PASSWORD=<your-local-password> \
--     -p 5433:5432 pgvector/pgvector:pg16
--   psql "postgresql://postgres:<your-local-password>@localhost:5433/postgres" \
--     -f genai/pgvector_schema.sql
-- Then set LEDGEROPS_VECTOR_STORE=pgvector (planned wiring; the default
-- in-process TF-IDF+BM25+SVD retriever in genai/rag.py needs no database).

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS policy_chunks (
    chunk_id        TEXT PRIMARY KEY,          -- e.g. fraud-investigation-policy.md#0
    source          TEXT NOT NULL,
    heading         TEXT NOT NULL,
    body            TEXT NOT NULL,
    -- 384 = common small embedding models (e.g. all-MiniLM-L6-v2, local/free).
    -- Must match the embedding model actually used; change together.
    embedding       vector(384),
    embedding_model TEXT NOT NULL,             -- versioned: re-embed on change
    kb_version      TEXT NOT NULL,             -- knowledge-base snapshot version
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Approximate nearest-neighbour index (cosine). Build after bulk insert.
CREATE INDEX IF NOT EXISTS policy_chunks_embedding_idx
    ON policy_chunks USING hnsw (embedding vector_cosine_ops);

-- Example semantic search (parameterised in real code, never string-built):
-- SELECT chunk_id, source, heading, 1 - (embedding <=> $1) AS cosine_similarity
-- FROM policy_chunks
-- WHERE embedding_model = $2 AND kb_version = $3
-- ORDER BY embedding <=> $1
-- LIMIT 4;
