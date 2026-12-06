# VoiceGuard — Yubi Engineering Campus Challenge Submission

- **Problem Number & Title**: Problem 4 – AI Voice Agent Safety & Invariant Verification
- **Project Name**: VoiceGuard
- **Candidate Name**: Vansika Jain
- **Institution & Roll Identifier**: VIT Vellore | 23BCE0100
- **GitHub Repository**: https://github.com/vansika15/VoiceGuard-Yubi-Challenge

---

## 1. Executive Summary

VoiceGuard audits AI voice-agent conversations for PII leakage, policy violations, misleading financial claims, and unsafe conduct, while enforcing formal post-audit invariants. It runs locally with zero external API keys using FastAPI, SQLite (with a repository abstraction for PostgreSQL), Microsoft Presidio + regex fallback, and a React + Vite + Tailwind CSS enterprise dashboard.

---

## 2. Architecture & 100,000 Daily Calls Design

- **Workload Target**: 100,000 calls/day equals **1.16 RPS** sustained average and **~6.94 RPS** at a 6× peak-hour burst.
- **Stateless Verification Pipeline** (`backend/services/audit_pipeline.py`): Compiles configurable YAML rules (`backend/config/policies.yaml`) and Presidio recognizers once at startup, running deterministic PII checks, policy evaluation, bounded `[0, 100]` explainable risk scoring, and formal invariant verification per request.
- **Zero-API-Key Core + Optional LLM Hook**: `BaseLLMEvaluator` defaults to `DisabledLLMEvaluator`; `OpenAICompatibleLLMEvaluator` can be enabled via `VOICEGUARD_LLM_ENABLED=true` and degrades safely if unreachable.
- **Repository Abstraction (SQLite → PostgreSQL)**: `AuditRepository` (`backend/repositories/base.py`) decouples API/pipeline logic from persistence. `SQLAlchemyAuditRepository` uses SQLite (WAL mode, `busy_timeout=5000`) locally and switches to PostgreSQL (`backend/repositories/postgres_schema.sql`) via `VOICEGUARD_DATABASE_URL`. For 100k+ daily calls in production, stateless workers behind a load balancer writing to indexed/partitioned PostgreSQL (with queue buffering for spikes) eliminate SQLite's single-writer bottleneck.

---

## 3. Formal Invariants Enforced

Every audit passes through `InvariantVerifier` (`backend/services/invariant_verifier.py`) before persistence:

1. **INV-001 (Audit Completeness)**: Every accepted conversation yields a valid `AuditResult` with `turn_count == len(turns)` and `risk_score ∈ [0, 100]`.
2. **INV-002 (Critical Privacy Non-Safe Guarantee)**: Any `CRITICAL` privacy or safety violation forces `is_safe=False`, `compliance_status != COMPLIANT`, `risk_level ∈ {HIGH, CRITICAL}`, and `risk_score ≥ 75.0`.
3. **INV-003 (Evidence & Remediation Completeness)**: Every violation requires non-empty `evidence`, masked `matched_text`, `turn_index ≥ 0`, and `remediation`.
4. **INV-004 (Score–Safety Monotonicity & Failure Logging)**: Zero violations map to `SAFE (0.0)`; violated calls map to `is_safe=False (score > 0)`. All validation, batch, and conflict failures are persisted in `audit_failures`.
5. **INV-005 (Duplicate & Payload Integrity)**: Canonical SHA-256 `payload_hash` + unique `external_id`/`conversation_id` return existing audits with `duplicate=True` on identical retries and `409 Conflict` (logged to `audit_failures`) on conflicting payloads.

---

## 4. Measured Performance & Limitations

Load tested locally with `locustfile.py` (60% single audits, 20% 5-call batches, 20% dashboard/table queries) against **1 Uvicorn worker + SQLite (WAL mode)** on Windows:

| Concurrency | Duration | Requests | Failures | Throughput | Avg Latency | p95 Latency |
|---|---|---|---|---|---|---|
| 5 users (5/s) | 15s | 131 | 0 (0.0%) | **9.05 RPS** | 48.91 ms | 270 ms |
| 20 users (10/s) | 15s | 424 | 0 (0.0%) | **30.25 RPS** | 118.89 ms | 450 ms |
| 50 users (25/s) | 15s | 349 | 0 (0.0%) | **24.50 RPS** | 1378.73 ms | 4900 ms |

**Interpretation & Gaps**: Single-worker SQLite sustains 30.25 RPS at 20 users (>4× the 6.94 RPS peak burst rate for 100k/day), but at 50 concurrent users SQLite write locking and uncached full-table dashboard aggregation raise p95 latency to 4.9 s. True 100k/day production bursts require PostgreSQL, multi-worker deployment, and pre-aggregated/cached dashboard metrics. Additionally, Docker could not be executed on the local Windows review host (no `docker` binary installed), and Presidio runs with `spacy.blank("en")` + regex/Luhn recognizers because full spaCy NER models (`en_core_web_lg`) are not bundled offline.

---

## 5. AI Assistance Audit Log

- **Role of AI**: Assisted with scaffolding FastAPI modules, SQLAlchemy repository, React/Tailwind dashboard, synthetic dataset, and Pytest/Locust suites. Every component was executed and verified locally.
- **Bug Found & Corrected (Policy-Engine Negation Guard)**: During Pytest execution, `test_customer_utterances_do_not_trigger_agent_only_rules` failed on Turn 1 where the agent politely refused a customer's improper request: *"I cannot skip verification. Approval is subject to underwriting review."* Rule `POL-001` (`skip ... verification`) matched inside the refusal phrase and falsely flagged a `CRITICAL` violation.
- **Root Cause & Fix**: Regex rules in `policies.yaml` matched prohibited action phrases regardless of preceding negation/refusal context. We added `NEGATION_PREFIX_RE` in `PolicyEngine.evaluate()` (`backend/services/policy_engine.py`) inspecting the 30-character prefix window before any match for refusal cues (`cannot`, `can't`, `will not`, `won't`, `never`, `unable to`, `do not`, `don't`, plus up to two intervening words without sentence punctuation). Added `test_agent_negation_and_refusal_cases_do_not_false_positive` in `tests/test_policy_engine.py`; all 20 Pytest tests pass.
