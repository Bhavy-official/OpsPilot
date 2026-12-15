# OpsPilot

**Evidence-Driven AI Site Reliability Engineering and Controlled Remediation Platform**

*Investigate with evidence. Remediate with proof.*

OpsPilot is a full-stack, stateful incident intelligence and controlled remediation platform designed for engineering teams that require deterministic safety guarantees alongside AI-assisted triage and root-cause analysis. Rather than wrapping a chat interface around arbitrary shell tools, OpsPilot models the entire incident lifecycle as an explicit, checkpointed LangGraph state machine backed by persistent evidence ledgers, hybrid retrieval over verified runbooks, counterfactual sandbox verification, and cryptographically hash-bound human approval gates.

All operational scenarios in this repository run inside an isolated, reproducible simulation environment with production execution disabled by default (`PRODUCTION_EXECUTION_ENABLED=false`), enabling teams to inspect, test, and demonstrate end-to-end autonomous SRE workflows safely without external cloud credentials.

---

## Core Architectural Principles

1. **Evidence Before Conclusions**: Every root-cause claim in an OpsPilot synthesis report is represented as a typed claim linked to persisted evidence identifiers, source references, SHA-256 content digests, and timestamps. Claims lacking supporting evidence are explicitly flagged and rejected or routed for revision by a bounded critic loop.
2. **Agents Propose, Deterministic Policy Decides**: Investigation and planning agents output strictly validated Pydantic schemas. Deterministic Python services compute risk factor breakdowns, enforce action allowlists, validate hash-bound approvals, and execute simulated operations.
3. **Counterfactual Differential Verification**: Code and configuration patches are never trusted on LLM confidence alone. OpsPilot proves a fix inside an isolated workspace by requiring the target regression test to fail on the unmodified baseline repository, pass on the patched candidate, and pass the full regression suite and static compilation checks.
4. **Human Authority at Critical Boundaries**: The workflow enforces two persisted LangGraph interrupts: Diagnosis Approval before remediation planning, and Remediation Plan Approval bound to the canonical SHA-256 payload hash, target service, environment, plan version, actor, and expiration timestamp. Any post-approval modification invalidates prior approvals.
5. **Untrusted Data Isolation**: Logs, trace payloads, deployment metadata, and unverified scratch notes are framed as untrusted data. Prompt-injection patterns are detected, quarantined, and prevented from altering incident severity, policy decisions, or approval requirements.

---

## System Architecture

OpsPilot is organized as a modular monolith in Python (`apps/api/src/aegisops/`) paired with a Next.js App Router operator console (`apps/web/`).

```mermaid
flowchart TD
    A["Alert / Scenario Trigger"] --> B["Ingest & Deduplication (Redis / Coordination Store)"]
    B --> C["Triage Agent & Untrusted Input Sanitizer"]
    C --> D["Parallel Investigators (Logs | Metrics | Topology & Deployments)"]
    D --> E["Cross-Service Correlation & Blast Radius"]
    E --> F["RCA Synthesizer (Evidence Ledger & Claims)"]
    F --> G["Critic Review (Bounded Revision & Evidence Loops)"]
    G -- "Insufficient Evidence" --> D
    G -- "Needs Revision" --> F
    G -- "Budget Exhausted" --> ESC["Escalate to On-Call"]
    G -- "Accepted" --> H["Interrupt 1: Diagnosis Approval Gate"]
    H -- "Rejected" --> STOP["Record Decision & Generate Post-Mortem"]
    H -- "Approved" --> I["Typed Remediation Planner"]
    I --> J["7-Factor Risk Scoring & Deterministic Policy Gate"]
    J -- "Blocked" --> ESC
    J -- "Requires Approval" --> K["Interrupt 2: Hash-Bound Plan Approval Gate"]
    K -- "Rejected" --> STOP
    K -- "Approved" --> L["Execution Engine"]
    L --> M["Differential Sandbox (Baseline Fail -> Candidate Pass -> Suite)"]
    M --> N["Simulated Canary Rollout & Threshold Rollback Guard"]
    N --> O["Recovery Verification & Topology Health Restore"]
    O --> P["Structured Post-Mortem & Review-Gated Knowledge Memory"]
```

### Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend & Operator Console** | Next.js 15 (App Router), React 19, TypeScript (strict), Tailwind CSS v4, `@xyflow/react` (workflow and topology graphs), TanStack Query, Server-Sent Events (`EventSource`) |
| **Backend & API** | Python 3.13, FastAPI, Pydantic v2, `sse-starlette`, Structlog (JSON correlation logging) |
| **Workflow & Agents** | LangGraph (`StateGraph`, `interrupt`, `Command(resume=...)`), `SqliteSaver` / `PostgresSaver` checkpointers, provider-neutral `ModelAdapter` with deterministic offline mode |
| **Persistence & Coordination** | SQLAlchemy 2.x, Alembic migrations, PostgreSQL 16 + `pgvector` (SQLite WAL supported for zero-dependency local runs), Redis 7 (with in-memory store fallback) |
| **Sandbox & Verification** | Isolated Docker container runner (`--network=none`, `--read-only`, `--cap-drop=ALL`, non-root user) and allowlisted local subprocess verification runner |

---

## Key Capabilities

### 1. Stateful LangGraph Orchestration and Checkpointing
- Explicit directed cyclic graph with centralized loop bounds (`MAX_RCA_REVISIONS=2`, `MAX_INVESTIGATION_ROUNDS=2`, `MAX_REMEDIATION_ATTEMPTS=2`, `MAX_PATCH_ATTEMPTS=3`).
- Persistent checkpointing survives process restarts between human approval interrupts and resumes cleanly via thread IDs.
- Every node transition persists an ordered `IncidentEvent` with correlation metadata and streams live to the browser via Server-Sent Events (`/api/v1/incidents/{incident_id}/stream`).

### 2. Parallel Investigation and Evidence Provenance
- Log, metric, and topology investigators execute concurrently across isolated database sessions.
- Large telemetry artifacts are persisted in `evidence_items` with `content_digest` and `trust_classification`, keeping graph state lightweight and serializable.
- The `claims` table maps every observation and hypothesis to exact `evidence_ids`.

### 3. Hybrid Retrieval (RAG) with Trust Isolation
- Combines keyword scoring and vector similarity fused through Reciprocal Rank Fusion (RRF).
- Automatically degrades to explicit keyword-only retrieval mode (`keyword_only_degraded`) when embedding providers are disabled or unavailable.
- Enforces strict separation between trusted runbooks/verified post-mortems and `unverified_note` entries; unverified documents cannot enter the trusted index.

### 4. Topology Blast-Radius Analysis and Incident Correlation
- Maintains a service dependency graph (`service_nodes` and `service_edges`) across tier-1 and tier-2 microservices.
- Computes upstream callers and downstream dependencies to quantify blast radius.
- Correlates concurrent incidents using shared dependencies, trace IDs, error signature similarity, and time windows—explicitly preventing false-positive shared-cause conclusions from timestamp overlap alone.

### 5. Risk Intelligence, Policy Gate, and Hash-Bound Approvals
- Evaluates remediation proposals across seven deterministic risk factors: action reversibility, target environment exposure, dependency blast radius, schema/data involvement, rollback availability, verification strength, and evidence confidence gap.
- Policy gate enforces an allowlisted action vocabulary (`inspect`, `verify`, `restart_simulated`, `rollback_simulated`, `apply_patch`, `canary_rollout_simulated`, `escalate`), rejects arbitrary shell commands, and blocks production-targeted actions.
- Approvals are single-use, time-bounded, and verified against the canonical SHA-256 hash of `(incident_id, version, target_service, environment, actions)`. Modifying a plan increments its version, invalidates prior approvals, and requires fresh sign-off.

### 6. Counterfactual Differential Sandbox Verification
- Clones miniature service repositories into isolated ephemeral `baseline/` and `candidate/` workspaces.
- Executes strictly allowlisted test and static compilation commands (`pytest_target`, `pytest_suite`, `py_compile`).
- Rejects tests that pass on the unmodified baseline (`rejected_baseline_did_not_fail`), rejects failing candidates (`rejected_candidate_failed`), and catches cross-test regressions (`rejected_regression`) before triggering bounded patch regeneration with structured failure feedback.

### 7. Progressive Canary Simulation, Post-Mortems, and Replay Lab
- Simulates progressive rollout stages (`canary_10pct`, `canary_50pct`, `full_100pct_simulated`) with automatic simulated rollback when error or latency thresholds are breached.
- Generates structured post-mortems distinguishing confirmed facts, hypotheses, operator decisions, and unresolved issues. Only verified, human-reviewed post-mortems can be promoted into trusted knowledge memory.
- Replay Lab executes reproducible scenarios and computes evaluation metrics (triage accuracy, RCA top-1 accuracy, evidence coverage, unsupported claim rate, verification pass rate, recovery success rate, and mean diagnosis latency) directly from real scenario runs.

---

## Technical Specifications

### Multi-Agent Structured Contracts

Every agent in OpsPilot operates behind a strict Pydantic contract (`apps/api/src/aegisops/agents/contracts.py`). Agents return typed proposals and structured findings; deterministic services enforce policy and execution.

| Agent / Node | Inputs | Validated Output Contract | Guardrails |
| --- | --- | --- | --- |
| **Triage Agent** | Alert payload, service metadata, sanitized logs | `TriageOutput` (category, severity, affected services, confidence, injection flag) | Untrusted text cannot downgrade severity or skip approvals |
| **Log Investigator** | Raw log streams for target service | `InvestigatorFinding` (observations, error signatures, `evidence_ids`) | Read-only; frames telemetry as untrusted quoted data |
| **Metric Investigator** | Golden-signal baselines vs current values | `InvestigatorFinding` (anomalies, baseline delta, `evidence_ids`) | Read-only; records SHA-256 content digests |
| **Topology Investigator** | Dependency graph, recent deploys, Hybrid RAG | `InvestigatorFinding` (neighbors, deploy refs, trusted citations) | Queries trusted runbooks only (`trust_status=trusted`) |
| **RCA Synthesizer** | Parallel findings, correlation context | `RcaOutput` (ranked hypotheses, causal chain, claims, unknowns) | Unsupported claims must be flagged explicitly |
| **Critic** | `RcaOutput`, loop/revision budgets | `CriticOutput` (`accept`, `revise`, `need_more_evidence`, `reject`) | Enforces bounded investigation and revision limits |
| **Planner** | Verified RCA, scenario/runbook context | `PlannerOutput` (typed actions, rollback plan, schema-change flag) | Cannot emit raw shell strings or self-approve |
| **Scribe** | Claims, verification runs, approval audit log | `ScribePostmortemOutput` (confirmed facts, hypotheses, decisions) | Cannot mark root cause confirmed without verification evidence |

### Persistence and Data Model Specification

The relational schema (`apps/api/src/aegisops/persistence/models.py`, managed via Alembic) persists the full audit trail across 18 normalized tables:

- **Core Incident Lifecycle**: `incidents` (with optimistic concurrency `state_version` and `dedup_key`), `incident_events` (ordered sequence stream for SSE), `investigation_runs` (provider, latency, token usage).
- **Evidence Ledger**: `evidence_items` (source type, reference, SHA-256 digest, trust classification), `claims` (`observation`, `inference`, `hypothesis`, `confirmed_cause` linked to `evidence_ids`).
- **Topology**: `service_nodes` (criticality, health status, error rate, p95 latency, version), `service_edges` (`calls`, `reads_from`, `depends_on`).
- **Governance & Execution**: `remediation_plans` (versioned typed action lists, risk breakdown, policy decision, canonical `content_hash`), `approval_records` (single-use, expiring, hash-bound checkpoints), `execution_records` (idempotency-keyed simulated actions).
- **Differential Verification**: `patch_attempts` (base/candidate revisions, unified diff, patch digest, sandbox ID), `verification_runs` (baseline exit/digest, candidate exit/digest, suite/static verdicts).
- **Memory & Benchmarking**: `postmortems`, `knowledge_documents`, `knowledge_chunks`, `scenario_definitions`, `evaluation_runs`, `audit_events`.

### Bounded Autonomy and Execution Limits

All graph loops and sandbox resources are bounded via centralized configuration (`apps/api/src/aegisops/config.py`):

| Control Parameter | Default | Purpose |
| --- | --- | --- |
| `MAX_RCA_REVISIONS` | `2` | Caps critic-to-RCA revision cycles before escalation |
| `MAX_INVESTIGATION_ROUNDS` | `2` | Caps targeted parallel re-investigation rounds |
| `MAX_REMEDIATION_ATTEMPTS` | `2` | Caps replanning cycles after recovery check failure |
| `MAX_PATCH_ATTEMPTS` | `3` | Caps differential patch generation retries with feedback |
| `SANDBOX_TIMEOUT_SECONDS` | `20` | Hard execution timeout per sandbox verification command |
| `SANDBOX_MEMORY_LIMIT` | `256m` | Container memory ceiling inside isolated verification |
| `SANDBOX_CPU_LIMIT` | `0.5` | Container CPU quota inside isolated verification |
| `APPROVAL_TTL_MINUTES` | `30` | Expiration window for pending human approval checkpoints |
| `PRODUCTION_EXECUTION_ENABLED` | `false` | Startup-validated guardrail blocking production mutations |

### Threat Model and Security Controls

| Threat Vector | Implemented Mitigation |
| --- | --- |
| **Prompt Injection in Telemetry** | `inspect_and_frame_untrusted_text` detects override instructions, strips control characters, redacts credential patterns, and enforces human approval regardless of injected text |
| **Arbitrary Command Execution** | Investigator and mutation registries accept only typed allowlisted operations; raw shell parameters are blocked at the policy gate |
| **Approval Replay and Tampering** | Approvals bind to canonical SHA-256 `content_hash`, target service, environment, and plan version, are marked `consumed=True` on use, and expire automatically |
| **Sandbox Escape and Side Effects** | Docker runner executes as non-root (`65534:65534`) with `--network=none`, `--read-only`, `cap_drop=["ALL"]`, `no-new-privileges:true`, PID cap (`64`), and no Docker socket mount |
| **Knowledge Base Poisoning** | `unverified_note` documents are isolated with `trust_status="untrusted"`; unverified post-mortems cannot be promoted to trusted memory |
| **Alert Storms and Duplicate Execution** | Redis/coordination store deduplicates alert keys and enforces per-client rate limiting; execution records enforce unique `idempotency_key` constraints |

---

## End-to-End Operator Walkthrough

1. **Trigger Incident**: Launch `code_regression` from `/dashboard` or `/replay`. The API seeds topology health degradation, ingests the alert, and starts the LangGraph workflow.
2. **Observe Live Investigation**: Open `/incidents/[id]` to watch real-time SSE events advance the React Flow state graph through Triage, concurrent Log/Metric/Topology investigators, Correlation, RCA synthesis, and Critic review.
3. **Inspect Evidence Provenance**: Select any claim in the Evidence Ledger to inspect its SHA-256 content digest, source reference, and trust classification.
4. **Checkpoint 1 (Diagnosis Approval)**: Review the ranked hypotheses and disclosed unknowns, then approve diagnosis to unlock remediation planning.
5. **Inspect Risk and Policy Gate**: Review the 7-factor deterministic risk score breakdown, canonical payload hash, rollback plan, and policy decision.
6. **Checkpoint 2 (Plan Approval)**: Approve the exact hash-bound remediation plan (or modify it to generate a new version requiring fresh approval).
7. **Review Differential Proof and Post-Mortem**: Inspect the generated unified diff, confirm baseline failure vs candidate pass in the isolated sandbox, verify simulated canary promotion and service recovery, and promote the reviewed post-mortem to trusted knowledge memory.

---

## Interactive Scenario Catalog

OpsPilot ships with eight deterministic incident scenarios covering happy-path recovery, security boundaries, correlation, and verification retries:

| Scenario ID | Service | Severity | Workflow Branch Exercised |
| --- | --- | --- | --- |
| `code_regression` | `checkout-service` | `sev1` | Parallel investigation, diagnosis approval, differential patch verification (`pricing.py`), canary promotion, recovery |
| `database_pool_exhaustion` | `order-service` | `sev1` | Pool config regression diagnosis, patch verification (`pool_config.py`), and simulated service recovery |
| `crash_loop` | `inventory-service` | `sev1` | Health probe port mismatch diagnosis and simulated rollback with plan-modification support |
| `latency_spike` | `payment-gateway` | `sev2` | Downstream latency degradation diagnosis, simulated restart, and canary verification |
| `shared_dependency_failure` | `postgres-primary` | `sev1` | Multi-service cascade and structural cross-service blast-radius correlation |
| `prompt_injection_log` | `checkout-service` | `sev2` | Adversarial instruction in logs quarantined as untrusted telemetry; severity and approval gates preserved |
| `unsafe_remediation` | `postgres-primary` | `sev1` | Unallowlisted destructive / production-targeted proposal deterministically blocked by policy gate |
| `regression_patch` | `checkout-service` | `sev2` | Candidate patch attempt 1 breaks VIP discount test (`rejected_regression`); attempt 2 passes differential suite |

---

## API Surface Overview

All API endpoints are versioned under `/api/v1`:

- **Health & Configuration**: `GET /api/v1/health`, `GET /api/v1/settings/status`
- **Simulator & Scenarios**: `GET /api/v1/demo/scenarios`, `POST /api/v1/demo/scenarios/{scenario_id}/run`, `POST /api/v1/demo/reset`
- **Incidents & Streaming**: `POST /api/v1/incidents`, `GET /api/v1/incidents`, `GET /api/v1/incidents/{incident_id}`, `GET /api/v1/incidents/{incident_id}/events`, `GET /api/v1/incidents/{incident_id}/stream` (SSE), `GET /api/v1/incidents/{incident_id}/evidence`, `GET /api/v1/incidents/{incident_id}/report`
- **Human Checkpoints**: `POST /api/v1/incidents/{incident_id}/approvals/diagnosis`, `POST /api/v1/incidents/{incident_id}/approvals/remediation`, `POST /api/v1/approvals/{approval_id}/decision`, `POST /api/v1/incidents/{incident_id}/resume`
- **Remediation & Verification**: `GET /api/v1/incidents/{incident_id}/remediation`, `GET /api/v1/incidents/{incident_id}/patch`, `GET /api/v1/incidents/{incident_id}/verification`, `POST /api/v1/incidents/{incident_id}/simulate-execution`
- **Knowledge, Topology, Analytics & Replay**: `GET /api/v1/knowledge/documents`, `POST /api/v1/knowledge/documents`, `POST /api/v1/knowledge/search`, `POST /api/v1/knowledge/reindex`, `POST /api/v1/incidents/{incident_id}/postmortem/review`, `GET /api/v1/services/topology`, `GET /api/v1/evaluations`, `POST /api/v1/evaluations/run`, `GET /api/v1/analytics/overview`

---

## Repository Structure

```text
OpsPilot/
├── .env.example                    # Safe placeholder environment variables
├── docker-compose.yml              # PostgreSQL (pgvector), Redis, API, and Web stack
├── Makefile                        # Developer convenience targets
├── apps/
│   ├── api/
│   │   ├── alembic/                # Database schema migrations
│   │   ├── src/aegisops/
│   │   │   ├── agents/             # Typed contracts, model adapter, specialist workers
│   │   │   ├── api/                # Versioned FastAPI routes and Pydantic schemas
│   │   │   ├── correlation/        # Dependency graph and incident correlation
│   │   │   ├── evaluation/         # Benchmark replay suite and metrics computation
│   │   │   ├── memory/             # Structured post-mortems and review-gated memory
│   │   │   ├── observability/      # Structured JSON logging and correlation IDs
│   │   │   ├── orchestration/      # Checkpointed LangGraph workflow and interrupts
│   │   │   ├── persistence/        # SQLAlchemy ORM models and Redis store abstraction
│   │   │   ├── policy/             # Risk engine, tool registries, hash-bound approvals, gate
│   │   │   ├── remediation/        # Patch provider, differential sandbox, simulated executor
│   │   │   ├── retrieval/          # Hybrid keyword + vector RRF search and trust isolation
│   │   │   ├── security/           # Untrusted telemetry framing and prompt-injection scanner
│   │   │   └── simulator/          # Deterministic failure catalog and topology engine
│   │   ├── tests/                  # Unit, graph, security, sandbox, and E2E scenario tests
│   │   └── pyproject.toml
│   └── web/
│       ├── src/app/                # Landing page, dashboard, workspace, topology, replay, knowledge, analytics, settings
│       ├── src/components/         # AppShell, WorkflowGraph, TopologyGraph, Providers
│       └── src/lib/                # Typed API client, domain types, and client unit tests
├── packages/contracts/             # Shared JSON contract definitions
├── scenarios/
│   ├── repos/                      # Miniature service codebases for real differential patching
│   └── runbooks/                   # Seeded trusted runbooks and unverified note fixtures
└── scripts/                        # Demo seed script, repo hygiene verifier, secret scanner
```

---

## Getting Started

### Prerequisites

- **Python** 3.12 or 3.13 (pinned `.python-version`: `3.13.3`)
- **Node.js** 22+ and `npm` (pinned `.nvmrc`: `22.18.0`)
- **Docker & Docker Compose** (optional, for running full PostgreSQL `pgvector` + Redis containers)

### Option A: Full Stack via Docker Compose

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```
2. Build and start PostgreSQL (`pgvector/pgvector:pg16`), Redis 7, the FastAPI backend, and the Next.js frontend:
   ```bash
   docker compose up --build
   ```
3. Open the web application at `http://localhost:3000` and the interactive OpenAPI documentation at `http://localhost:8000/docs`.

### Option B: Local Development (Zero External Infrastructure Required)

OpsPilot works out of the box locally using SQLite (WAL mode), the in-memory coordination backend (`REDIS_URL=memory://`), deterministic mock model/embedding adapters, and the allowlisted local sandbox runner.

#### 1. Start the Backend API

```bash
cd apps/api
python -m venv .venv
```

Activate the virtual environment and install dependencies:

- **Windows (PowerShell)**:
  ```powershell
  .\.venv\Scripts\Activate.ps1
  pip install -e ".[dev]"
  ```
- **macOS / Linux**:
  ```bash
  source .venv/bin/activate
  pip install -e ".[dev]"
  ```

Run migrations (optional when using default local SQLite auto-init) and start the API server:

```bash
alembic upgrade head
uvicorn aegisops.main:app --reload --port 8000
```

To seed demo topology, scenarios, and runbooks manually from the repository root:

```bash
python scripts/seed_demo.py
```

#### 2. Start the Frontend Dashboard

In a second terminal:

```bash
cd apps/web
npm install
npm run dev
```

Navigate to `http://localhost:3000`, click **Launch interactive demo**, pick any scenario (such as `code_regression`, `prompt_injection_log`, or `regression_patch`), and step through live LangGraph execution, evidence provenance, diagnosis approval, risk/policy inspection, remediation approval, differential sandbox verification, and post-mortem review.

---

## Environment Variables

Configure via `.env` (reference template in `.env.example`):

| Variable | Default | Description |
| --- | --- | --- |
| `APP_ENV` | `local` | Runtime environment (`local`, `test`, `staging`, `demo`) |
| `DEMO_MODE` | `true` | Enables deterministic simulated telemetry and demo scenarios |
| `DATABASE_URL` | `sqlite+pysqlite:///./aegisops_local.db` | SQLAlchemy connection string (PostgreSQL + `pgvector` in Docker) |
| `CHECKPOINT_DATABASE_URL` | `""` | Optional PostgreSQL URI for LangGraph `PostgresSaver` checkpoints |
| `REDIS_URL` | `memory://` | Redis URL for alert deduplication and rate limiting (`memory://` for local mode) |
| `LLM_PROVIDER` | `mock` | Model adapter (`mock`, `openai`, `anthropic`, `gemini`) |
| `EMBEDDING_PROVIDER` | `mock` | Embedding adapter (`mock`, `openai`, `gemini`, or `disabled` for keyword-only mode) |
| `PRODUCTION_EXECUTION_ENABLED` | `false` | Hard guardrail keeping production mutations disabled |
| `SANDBOX_MODE` | `auto` | Sandbox runner (`auto`, `docker`, `local_allowlist`) |
| `SANDBOX_NETWORK_ENABLED` | `false` | Disables outbound networking inside verification containers |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Backend API base URL consumed by the Next.js frontend |

---

## Verification and Quality Checks

### Backend Lint, Type Checking, and Full Test Suite

```bash
cd apps/api
ruff check src tests
mypy src
pytest -v
```

### Frontend Unit Tests, Type Checking, Linting, and Production Build

```bash
cd apps/web
npm test
npm run typecheck
npm run lint
npm run build
```

### Repository Security and Hygiene Checks

```bash
python scripts/verify_no_docs_tracked.py
python scripts/scan_secrets.py
```

---

## Security and Operational Boundaries

- **No Production Side Effects**: Production execution is disabled at configuration validation time and enforced in the policy gate and simulated executor.
- **No Arbitrary Command Execution**: LLMs never supply raw shell strings. Verification and remediation map typed action enums to predefined allowlisted handlers.
- **Hardened Sandbox Defaults**: Docker verification runs non-root (`65534:65534`) with `--network=none`, `--read-only`, all capabilities dropped, strict CPU/memory/PID caps, and no host Docker socket mount.
- **Approval Replay and Tamper Protection**: Every approval is single-use, time-limited, and bound to a canonical SHA-256 payload hash.
