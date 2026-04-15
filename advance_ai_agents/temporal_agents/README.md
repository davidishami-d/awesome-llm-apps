# Temporal Agents

This directory contains two production-ready agentic systems built on [Temporal](https://temporal.io/) — a durable workflow orchestration platform that provides retries, timeouts, and exactly-once execution guarantees for long-running AI pipelines.

---

## Projects

### 1. [devops_monitoring_temporal_agent/](devops_monitoring_temporal_agent/)

**Ops Sentinel** — A natural-language DevOps assistant that converts operator requests into reliable Docker operational steps.

**How it works:**
1. User submits a request (e.g. "restart redis and check health")
2. `build_execution_plan_activity` calls Nebius LLM (AWS Strands) to produce a comma-separated action plan
3. `OpsSentinelWorkflow` dispatches each step as a Temporal activity:
   - `inspect[:filter]` — list containers
   - `health[:service]` — CPU/memory health
   - `logs:service[:lines]` — tail container logs
   - `recycle:service` — restart a container

**Stack:** Temporal, Docker SDK, Nebius AI (via AWS Strands/LiteLLM), Python asyncio

**Run:**
```bash
temporal server start-dev
python console.py worker   # start the Temporal worker
python console.py          # interactive console
```

---

### 2. [temporal_transaction_processing_ai_agent/](temporal_transaction_processing_ai_agent/)

**Enterprise Fraud Detection** — A durable, AI-powered transaction processing pipeline with vector similarity search, LLM-based fraud analysis, and human-in-the-loop escalation.

**8-step workflow (`TransactionProcessingWorkflow`):**
1. Generate OpenAI embedding for vector search
2. Search Couchbase vector index for similar historical transactions
3. Apply deterministic business rules (amount limits, sanctions, velocity)
4. Analyze with LLM — returns `approve` / `reject` / `escalate` + confidence + risk score
5. [If escalated] Wait up to 7 days for human reviewer signal
6. Save decision to Couchbase
7. Update transaction status

**Observability:**
- Temporal UI for workflow state inspection
- `get_state()` query handler for live state polling
- `human_review_complete(decision)` signal for human escalation resolution

**Stack:** Temporal, Couchbase (vector search + FTS), OpenAI API, FastAPI, Streamlit, Docker Compose

**Run:**
```bash
./scripts/quick_setup.sh
# or
docker-compose up -d
# Streamlit dashboard at http://localhost:8501
```

---

## Why Temporal?

Both projects use Temporal because AI pipelines that call external APIs need:
- **Automatic retries** with backoff on transient failures (LLM timeouts, DB hiccups)
- **Durable execution** — if the worker crashes mid-pipeline, Temporal replays from the last completed activity
- **Human-in-the-loop** — Temporal signals allow workflows to pause indefinitely for human input without polling
- **Observability** — every workflow execution, retry, and failure is recorded in the Temporal UI
