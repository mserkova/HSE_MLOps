
-- Расширение для векторов
CREATE EXTENSION IF NOT EXISTS vector;

-- ===== СХЕМА ДОМЕНА (NimbusDesk) =====
CREATE SCHEMA IF NOT EXISTS domain;

CREATE TABLE IF NOT EXISTS domain.identities (
    user_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'operator'))
);

CREATE TABLE IF NOT EXISTS domain.accounts (
    tenant_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    plan TEXT NOT NULL,
    region TEXT NOT NULL,
    storage_used_gib INTEGER NOT NULL,
    storage_limit_gib INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS domain.service_statuses (
    service_id TEXT NOT NULL,
    region TEXT NOT NULL,
    status TEXT NOT NULL,
    incident_id TEXT,
    description TEXT,
    PRIMARY KEY (service_id, region)
);

CREATE TABLE IF NOT EXISTS domain.tickets (
    ticket_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES domain.identities(user_id),
    tenant_id TEXT NOT NULL,
    service_id TEXT NOT NULL,
    subject TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL,
    status TEXT NOT NULL
);

-- ===== ДИАЛОГИ И ЗАПРОСЫ =====
CREATE TABLE IF NOT EXISTS dialogs (
    dialog_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS messages (
    message_id BIGSERIAL PRIMARY KEY,
    dialog_id TEXT NOT NULL REFERENCES dialogs(dialog_id),
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS agent_requests (
    request_id TEXT PRIMARY KEY,
    dialog_id TEXT NOT NULL REFERENCES dialogs(dialog_id),
    user_id TEXT NOT NULL,
    idempotency_key TEXT,
    state TEXT NOT NULL,
    trace JSONB,
    created_at TIMESTAMPTZ DEFAULT now(),
    finished_at TIMESTAMPTZ
);

-- ===== RAG =====
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    title TEXT NOT NULL,
    text TEXT NOT NULL,
    status TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    embedding vector(1024),
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chunks_status ON knowledge_chunks(status);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON knowledge_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- ===== ПАМЯТЬ =====
CREATE TABLE IF NOT EXISTS memory_facts (
    fact_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    memory_key TEXT NOT NULL,
    value TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    deleted BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE (user_id, memory_key)
);

CREATE TABLE IF NOT EXISTS memory_index (
    fact_id TEXT NOT NULL REFERENCES memory_facts(fact_id) ON DELETE CASCADE,
    user_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    embedding vector(1024),
    PRIMARY KEY (fact_id, version)
);

-- ===== ПРЕДЛОЖЕНИЯ ОБРАЩЕНИЙ =====
CREATE TABLE IF NOT EXISTS proposals (
    proposal_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    dialog_id TEXT NOT NULL REFERENCES dialogs(dialog_id),
    content TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now(),
    confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    ticket_id TEXT
);


CREATE TABLE IF NOT EXISTS domain.idempotency (
    idempotency_key TEXT PRIMARY KEY,
    ticket_id TEXT NOT NULL REFERENCES domain.tickets(ticket_id),
    user_id TEXT NOT NULL
);