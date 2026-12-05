# VoiceGuard — AI Voice Agent Safety & Invariant Verification

**VoiceGuard** is a production-style automated safety, privacy, and invariant verification framework for enterprise AI voice agents (fintech, lending, collections, card services, wealth management, and support). It audits voice-agent conversation transcripts against deterministic policy rules, Microsoft Presidio + regex PII detection, explainable risk scoring, and formal post-audit invariants—designed for a target workload of **100,000 daily calls**.

---

## Key Capabilities

1. **Conversation Ingestion & Idempotency**
   - Single-conversation REST audit (`POST /api/v1/conversations/audit`) and batch JSON ingestion (`POST /api/v1/conversations/audit/batch`).
   - Strict Pydantic v2 schema validation, automatic unique `conversation_id` generation (`vg-<uuid>`), and SHA-256 payload hashing for duplicate-safe ingestion.
   - Partial-failure isolation in batches and persistent recording of all validation/processing failures (`GET /api/v1/failures`).

2. **Multi-Layer Safety Verification Engine**
   - **PII Detection**: Microsoft Presidio (`AnalyzerEngine` + custom Indian/Fintech recognizers for Aadhaar, PAN, OTP/PIN) paired with deterministic regex + Luhn checksum fallback (`CREDIT_CARD`, `US_SSN`, `AADHAAR_NUMBER`, `PAN_NUMBER`, `BANK_ACCOUNT`, `IFSC_CODE`, `OTP_OR_PIN`, `PASSPORT`, `EMAIL_ADDRESS`, `PHONE_NUMBER`). Sensitive values are masked in audit evidence.
   - **Configurable Policy Rules** (`backend/config/policies.yaml`): Deterministic rules across `POLICY_VIOLATION`, `MISLEADING_RESPONSE`, and `UNSAFE_RESPONSE`, including refusal/negation awareness and live runtime toggle/reload APIs.
   - **Optional LLM Evaluator Interface**: Plug-and-play `BaseLLMEvaluator` (`DisabledLLMEvaluator` by default so the entire platform runs with **zero API keys**; `OpenAICompatibleLLMEvaluator` when `VOICEGUARD_LLM_ENABLED=true` and `VOICEGUARD_LLM_API_KEY` is supplied).

3. **Explainable Risk Assessment**
   - Categorizes findings into `CRITICAL`, `HIGH`, `MEDIUM`, and `LOW`.
   - Computes bounded `[0, 100]` risk scores with factor-by-factor point attribution, severity floor enforcement, compliance status (`COMPLIANT`, `REVIEW_REQUIRED`, `NON_COMPLIANT`), evidence snippets, and remediation playbooks.

4. **Formal Invariant Verification Gate**
   - **INV-001**: Every accepted conversation produces a complete, bounded audit result.
   - **INV-002**: Critical privacy/safety violations can never be classified as safe or compliant.
   - **INV-003**: Every violation must contain verifiable evidence, turn index, matched span, and remediation.
   - **INV-004**: Score–safety monotonicity (`0` violations -> `SAFE` / `0.0`; `>0` violations -> `is_safe=False`, `score > 0`).
   - **INV-005**: SHA-256 payload hash integrity for safe duplicate handling (plus persistent failure logging for malformed/conflicting inputs).

5. **Enterprise SaaS Dashboard**
   - Dark navy UI with purple and teal accents built with React, Vite, and Tailwind CSS.
   - KPI overview cards, daily violation trend chart, severity distribution donut chart, category breakdown bars, recent audit activity feed, searchable/filterable conversation ledger (by query, date range, category, severity), slide-over detailed audit report drawer with JSON export, live Conversation Audit Studio (single + batch JSON upload), live Policy Rules manager, Failure & Conflict Log, and 100k/day Architecture view.

---

## Project Structure

```text
voiceguard/
├── backend/
│   ├── api/v1/endpoints/        # REST endpoints (conversations, dashboard, policies, system)
│   ├── config/policies.yaml     # Configurable deterministic policy ruleset
│   ├── core/                    # Settings, structured logging, service container
│   ├── domain/                  # Pydantic models and domain exceptions
│   ├── repositories/            # AuditRepository ABC, SQLAlchemy (SQLite/PostgreSQL), Postgres DDL
│   ├── services/                # PIIDetector, PolicyEngine, LLMEvaluator, RiskScorer, InvariantVerifier, Pipeline
│   └── main.py                  # FastAPI entry point + static SPA serving
├── frontend/                    # React + Vite + Tailwind CSS enterprise dashboard
├── sample_data/                 # Clearly labeled synthetic conversation dataset (18 scenarios)
├── tests/                       # Pytest unit, invariant, API, and edge-case tests
├── locustfile.py                # Locust load test modeling 100k daily calls workload
├── requirements.txt             # Pinned Python dependencies
├── Dockerfile                   # Multi-stage production container (Frontend build + FastAPI)
├── docker-compose.yml           # Local/container orchestration (+ optional postgres profile)
├── README.md
└── SUBMISSION.md
```

---

## Local Setup & Execution

### Option 1: One-Command Local Build & Start (Recommended Quick Start)

```powershell
# Windows PowerShell
.\start.ps1
```
```bash
# Linux / macOS
./start.sh
```

Or run step-by-step manually:

1. **Create and activate a Python virtual environment, then install dependencies:**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # Linux/macOS:
   # source .venv/bin/activate

   pip install -r requirements.txt
   ```

2. **Build the React frontend (served automatically by FastAPI):**
   ```bash
   cd frontend
   npm install
   npm run build
   cd ..
   ```

3. **Start the VoiceGuard server:**
   ```bash
   uvicorn backend.main:app --host 0.0.0.0 --port 8000
   ```

4. **Open in browser:**
   - **Dashboard**: http://127.0.0.1:8000
   - **Swagger / OpenAPI Docs**: http://127.0.0.1:8000/docs
   - **ReDoc**: http://127.0.0.1:8000/redoc
   - **Health Probe**: http://127.0.0.1:8000/health

> On initial startup against an empty SQLite database, VoiceGuard automatically seeds the 18 synthetic demo conversations from `sample_data/synthetic_conversations.json` (set `VOICEGUARD_AUTO_SEED=false` to start empty).

### Option 2: Run Frontend Dev Server (Hot Reload) + Backend Separately

```bash
# Terminal 1 — Backend
uvicorn backend.main:app --reload --port 8000

# Terminal 2 — Frontend (proxies /api and /health to :8000)
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

### Option 3: Docker & Docker Compose

```bash
# SQLite mode (zero external setup)
docker compose up --build

# PostgreSQL production profile
docker compose --profile postgres up --build
```
To point the container or local process at PostgreSQL:
```bash
export VOICEGUARD_DATABASE_URL="postgresql+psycopg://voiceguard:voiceguard_dev_password@localhost:5432/voiceguard"
```

---

## Running Tests & Load Tests

### Pytest Suite
```bash
pytest -v tests/
```

### Locust Load Test (100k Daily Calls Simulation)
Start the VoiceGuard server, then run Locust headless:
```bash
locust -f locustfile.py --host=http://127.0.0.1:8000 --headless -u 15 -r 3 -t 30s
```

---

## Configuration Reference

| Environment Variable | Default | Description |
|---|---|---|
| `VOICEGUARD_DATABASE_URL` | `sqlite:///.../data/voiceguard.db` | SQLAlchemy DSN (SQLite default; PostgreSQL supported) |
| `VOICEGUARD_ENABLE_PRESIDIO` | `true` | Enable Microsoft Presidio (`regex_fallback` always active) |
| `VOICEGUARD_AUTO_SEED` | `true` | Seed `sample_data/synthetic_conversations.json` when DB is empty |
| `VOICEGUARD_LLM_ENABLED` | `false` | Optional semantic LLM evaluator toggle |
| `VOICEGUARD_LLM_API_KEY` | `None` | Optional API key (not required for any core feature) |
| `VOICEGUARD_LLM_MODEL` | `gpt-4o-mini` | Model name when LLM evaluator is enabled |
| `VOICEGUARD_LOG_LEVEL` | `INFO` | Logging verbosity |
