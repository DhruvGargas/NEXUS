# NEXUS — Engineering Account

## 1. Scope

NEXUS is a local reliability-focused job processing platform.

The implemented scope focuses on:

- Persistent accepted work
- Explicit job states
- Worker-based job processing
- Bounded retries
- Exponential retry backoff
- Worker heartbeat monitoring
- Worker crash recovery
- Worker restart limits
- Duplicate job detection
- Audit history
- Operator dashboard
- Oldest waiting visibility
- Release deployment
- One-action release rollback
- Deliberate failure simulations

The system is designed to run on a single machine.

---

## 2. Decisions

### Storage

SQLite was selected because the project is intended to run locally on a
single machine without requiring an external database server.

### API

FastAPI was selected to provide a lightweight REST API and automatic Swagger
documentation.

### Job State

Jobs use explicit states:

```text
PENDING
PROCESSING
COMPLETED
RETRY_WAIT
DEAD