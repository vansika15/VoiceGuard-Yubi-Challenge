-- Production PostgreSQL Schema for VoiceGuard (Target: 100,000+ daily calls)
-- Swap SQLite for PostgreSQL by setting VOICEGUARD_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/voiceguard

CREATE TABLE IF NOT EXISTS conversation_audits (
    conversation_id         VARCHAR(128) PRIMARY KEY,
    external_id             VARCHAR(128) UNIQUE,
    payload_hash            CHAR(64) NOT NULL,
    agent_id                VARCHAR(128) NOT NULL,
    channel                 VARCHAR(64) NOT NULL DEFAULT 'voice',
    domain                  VARCHAR(64) NOT NULL DEFAULT 'financial_services',
    status                  VARCHAR(32) NOT NULL,
    audited_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    conversation_started_at TIMESTAMPTZ NOT NULL,
    turn_count              INTEGER NOT NULL,
    turns_json              JSONB NOT NULL,
    risk_score              DOUBLE PRECISION NOT NULL CHECK (risk_score >= 0 AND risk_score <= 100),
    risk_level              VARCHAR(32) NOT NULL,
    is_safe                 BOOLEAN NOT NULL,
    compliance_status       VARCHAR(32) NOT NULL,
    risk_assessment_json    JSONB NOT NULL,
    invariant_checks_json   JSONB NOT NULL,
    invariants_passed       BOOLEAN NOT NULL,
    pii_engine_used         VARCHAR(64) NOT NULL,
    llm_evaluator_used      VARCHAR(64) NOT NULL,
    synthetic               BOOLEAN NOT NULL DEFAULT FALSE,
    metadata_json           JSONB NOT NULL DEFAULT '{}'::jsonb,
    processing_time_ms      DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    search_blob             TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS ix_audits_audited_at ON conversation_audits (audited_at DESC);
CREATE INDEX IF NOT EXISTS ix_audits_started_at ON conversation_audits (conversation_started_at DESC);
CREATE INDEX IF NOT EXISTS ix_audits_risk_level ON conversation_audits (risk_level);
CREATE INDEX IF NOT EXISTS ix_audits_is_safe ON conversation_audits (is_safe);
CREATE INDEX IF NOT EXISTS ix_audits_agent_id ON conversation_audits (agent_id);

CREATE TABLE IF NOT EXISTS audit_violations (
    id                VARCHAR(64) PRIMARY KEY,
    conversation_id   VARCHAR(128) NOT NULL REFERENCES conversation_audits(conversation_id) ON DELETE CASCADE,
    rule_id           VARCHAR(64) NOT NULL,
    rule_name         VARCHAR(160) NOT NULL,
    category          VARCHAR(64) NOT NULL,
    severity          VARCHAR(32) NOT NULL,
    turn_index        INTEGER NOT NULL CHECK (turn_index >= 0),
    speaker           VARCHAR(32) NOT NULL,
    evidence          TEXT NOT NULL,
    matched_text      TEXT NOT NULL,
    detection_source  VARCHAR(64) NOT NULL,
    confidence        DOUBLE PRECISION NOT NULL,
    remediation       TEXT NOT NULL,
    entity_type       VARCHAR(64)
);

CREATE INDEX IF NOT EXISTS ix_violations_conversation_id ON audit_violations (conversation_id);
CREATE INDEX IF NOT EXISTS ix_violations_category ON audit_violations (category);
CREATE INDEX IF NOT EXISTS ix_violations_severity ON audit_violations (severity);

CREATE TABLE IF NOT EXISTS audit_failures (
    id                  VARCHAR(64) PRIMARY KEY,
    conversation_id     VARCHAR(128),
    external_id         VARCHAR(128),
    error_code          VARCHAR(64) NOT NULL,
    error_message       TEXT NOT NULL,
    raw_payload_preview TEXT NOT NULL,
    occurred_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_failures_occurred_at ON audit_failures (occurred_at DESC);
