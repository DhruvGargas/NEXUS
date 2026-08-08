# NEXUS — Reliable Local Job Processing Platform

NEXUS is a local reliability-focused job processing platform designed to demonstrate
durable work handling, bounded retries, worker recovery, audit history, release
rollback, and operator visibility.

The system runs entirely on one machine and provides an operator dashboard for
observing jobs, workers, failures, and releases.

---

## Features

NEXUS currently provides:

- Persistent job storage using SQLite
- Explicit job lifecycle states
- Reliable job processing using workers
- Bounded retries
- Exponential retry backoff
- Worker heartbeat monitoring
- Worker crash simulation
- Worker restart and job recovery
- Worker restart limits
- Worker disabling after repeated crashes
- Duplicate job detection
- Audit/event history
- Real-time operator dashboard
- Job status monitoring
- Worker health monitoring
- Oldest waiting job monitoring
- Event search and filtering
- Release deployment
- Release history
- One-action release rollback
- Normal job simulation
- Job failure simulation
- Slow worker simulation

---

# 1. Problem Statement

Reliable job processing systems must continue operating correctly when jobs fail,
workers crash, or releases need to be reverted.

NEXUS demonstrates how a local infrastructure platform can:

1. Accept and persist work.
2. Process jobs using workers.
3. Track the state of every job.
4. Retry failed jobs within defined limits.
5. Recover unfinished jobs after worker failure.
6. Prevent infinite retry and restart loops.
7. Maintain an audit history.
8. Provide operators with a clear dashboard.
9. Deploy and roll back releases safely.
10. Deliberately simulate failures for testing.

The primary goal is not simply to process jobs, but to make system behaviour
observable and recoverable when things go wrong.

---

# 2. Architecture

```text
                         ┌─────────────────────┐
                         │      Operator       │
                         │      Dashboard      │
                         └──────────┬──────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │       FastAPI       │
                         │        API          │
                         └──────────┬──────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
                    ▼                               ▼
          ┌─────────────────────┐        ┌─────────────────────┐
          │       SQLite        │        │   Worker Manager    │
          │   Persistent State  │        │                     │
          └─────────────────────┘        └──────────┬──────────┘
                                                    │
                                                    ▼
                                         ┌─────────────────────┐
                                         │       Worker        │
                                         │                     │
                                         └─────────────────────┘
```

---

# 3. Job Lifecycle

Jobs move through explicit states.

```text
PENDING
   │
   ▼
PROCESSING
   │
   ├──────────────────────┐
   │                      │
   ▼                      ▼
COMPLETED             RETRY_WAIT
                          │
                          ▼
                       PROCESSING
                          │
                          ├───────────────┐
                          │               │
                          ▼               ▼
                     COMPLETED           DEAD
```

The system prevents jobs from retrying forever by applying a maximum attempt
limit.

---

# 4. Project Structure

```text
nexus/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── dashboard.html
│   │
│   └── workers/
│       ├── worker.py
│       └── manager.py
│
├── data/
│   └── nexus.db
│
├── tests/
│
├── requirements.txt
├── README.md
└── ACCOUNT.md
```

The Python virtual environment is local development infrastructure and should
not be committed to the repository.

---

# 5. Requirements

NEXUS requires:

- Python 3.11 or newer
- pip
- Windows, Linux, or macOS

---

# 6. Installation

Open a terminal in the project directory.

```powershell
cd nexus
```

Create the virtual environment:

```powershell
python -m venv venv
```

Activate it on Windows:

```powershell
venv\Scripts\activate
```

Install the required packages:

```powershell
pip install -r requirements.txt
```

---

# 7. Start the API

Open Terminal 1.

Activate the environment:

```powershell
venv\Scripts\activate
```

Start FastAPI:

```powershell
uvicorn app.main:app --reload
```

The API will run at:

```text
http://127.0.0.1:8000
```

---

# 8. Start the Worker Manager

Open Terminal 2.

Activate the environment:

```powershell
venv\Scripts\activate
```

Start the manager:

```powershell
python -m app.workers.manager
```

Expected output:

```text
[MANAGER] Starting worker-1...
[worker-1] Registered successfully.
[worker-1] Worker started.
[worker-1] heartbeat
```

The worker should continue sending heartbeat messages.

---

# 9. Open the Dashboard

Open:

```text
http://127.0.0.1:8000/dashboard
```

The dashboard provides:

- System health
- Waiting jobs
- Processing jobs
- Completed jobs
- Dead jobs
- Worker count
- Oldest waiting job age
- Worker health
- Worker heartbeat information
- Restart information
- Audit history
- Event search
- Event filtering
- Release history
- Release rollback
- Failure simulation controls

---

# 10. API Documentation

FastAPI automatically provides Swagger API documentation.

Open:

```text
http://127.0.0.1:8000/docs
```

Use this interface to inspect and manually test the available API endpoints.

---

# 11. Health Check

Open:

```text
http://127.0.0.1:8000/health
```

Expected response:

```json
{
  "status": "healthy",
  "service": "NEXUS"
}
```

---

# 12. Testing Normal Job Processing

Open the dashboard.

Navigate to:

```text
Failure Simulation Lab
```

Select:

```text
Normal Job
```

Click:

```text
Run Test
```

Expected worker output:

```text
Job ... claimed
Processing job
Job ... processed successfully
Job ... -> COMPLETED
```

Expected lifecycle:

```text
PENDING
   ↓
PROCESSING
   ↓
COMPLETED
```

This verifies the normal job-processing path.

---

# 13. Testing Job Failure and Retry

From the dashboard:

```text
Failure Simulation Lab
        ↓
Job Failure
        ↓
Trigger
```

The worker should show repeated attempts.

Expected behaviour:

```text
attempt 1/5
     ↓
RETRY_WAIT
     ↓
attempt 2/5
     ↓
RETRY_WAIT
     ↓
attempt 3/5
     ↓
RETRY_WAIT
     ↓
attempt 4/5
     ↓
RETRY_WAIT
     ↓
attempt 5/5
     ↓
DEAD
```

The retry delay increases between attempts.

Typical observed delays are:

```text
2 seconds
4 seconds
8 seconds
16 seconds
```

This demonstrates bounded retry behaviour and exponential backoff.

---

# 14. Testing Worker Crash Recovery

From the dashboard:

```text
Failure Simulation Lab
        ↓
Worker Crash
        ↓
Trigger
```

Expected sequence:

```text
Worker processes job
        ↓
Worker crashes
        ↓
Manager detects stopped worker
        ↓
Manager restarts worker
        ↓
Job is recovered
        ↓
Job continues processing
```

Expected messages include:

```text
CRASHING INTENTIONALLY!
[MANAGER] worker-1 process stopped.
[MANAGER] Starting worker-1...
[worker-1] Registered successfully.
[worker-1] Recovered ...
```

This demonstrates recovery of unfinished work after worker failure.

---

# 15. Testing Worker Restart Limits

Trigger repeated worker crashes.

The manager should restart the worker within its configured restart limit.

After repeated failures, the worker should eventually be disabled.

Expected behaviour:

```text
Worker crash
     ↓
Worker restart
     ↓
Worker crash
     ↓
Worker restart
     ↓
Repeated failure
     ↓
Restart limit reached
     ↓
Worker disabled
```

This prevents an infinite worker crash/restart loop.

---

# 16. Testing Duplicate Jobs

Open:

```text
http://127.0.0.1:8000/docs
```

Find:

```text
POST /jobs
```

Click:

```text
Try it out
```

Submit:

```json
{
  "id": "duplicate-test-001",
  "type": "demo",
  "payload": {
    "message": "duplicate test"
  }
}
```

Execute the request once.

Then execute the exact same request again.

The second submission should be rejected as a duplicate job ID instead of creating
another independent job.

---

# 17. Testing Persistent Work

Submit a job through the API.

The job state is stored in:

```text
data/nexus.db
```

Stop the API:

```text
CTRL + C
```

Start it again:

```powershell
uvicorn app.main:app --reload
```

The persistent job data should remain available after the API restart.

---

# 18. Testing Slow Processing

Open the dashboard.

Navigate to:

```text
Failure Simulation Lab
        ↓
Slow Worker
        ↓
Trigger
```

The job should remain visible while it is processing.

During the processing period, the dashboard should show the job under:

```text
Processing
```

After processing finishes, the job should move to:

```text
Completed
```

---

# 19. Testing Audit History

Open the dashboard and find:

```text
Recent Activity
```

The audit history records important system activity.

Examples include:

```text
Job accepted
Job processing
Job completed
Job retry
Worker restart
Job recovered
Job dead
Release changes
```

Use the search box to search for:

```text
retry
```

```text
worker
```

```text
crash
```

Use the event filter to select:

```text
All events
Jobs
Workers
Releases
```

This allows an operator to reconstruct recent system activity.

---

# 20. Testing Oldest Waiting

To test the Oldest Waiting metric correctly, first stop the worker manager
while keeping FastAPI running.

Keep Terminal 1 running.

Stop Terminal 2 with:

```text
CTRL + C
```

Create a new job using:

```text
http://127.0.0.1:8000/docs
```

Use:

```text
POST /jobs
```

The job should remain in:

```text
PENDING
```

because there is no worker processing it.

Open:

```text
http://127.0.0.1:8000/dashboard
```

The dashboard should display:

```text
Oldest Waiting
```

The value should increase while the job remains pending.

For example:

```text
5s
10s
15s
20s
```

Start the worker manager again:

```powershell
python -m app.workers.manager
```

The worker should claim the waiting job.

Once the queue is empty, the dashboard should return:

```text
Oldest Waiting
0s
```

---

# 21. Testing Release Deployment

Open the dashboard.

Find:

```text
Active Release
```

Click:

```text
+ Deploy Release
```

Deploy:

```text
v1
```

Then deploy:

```text
v2
```

The dashboard should show:

```text
Current Release

v2
```

and provide the previous release as the rollback target.

---

# 22. Testing One-Action Release Rollback

With:

```text
v2
```

currently active and:

```text
v1
```

available as the rollback target:

Click:

```text
Rollback
```

Confirm the action.

Expected result:

```text
v2
 ↓
Rollback
 ↓
v1
```

The release history should also record the rollback.

This demonstrates that a release can be undone using one operator action.

---

# 23. Failure Simulation Summary

NEXUS currently provides deliberate failure simulations for:

| Simulation | Purpose |
|---|---|
| Normal Job | Verify successful processing |
| Job Failure | Verify retries and backoff |
| Worker Crash | Verify worker restart and job recovery |
| Slow Worker | Verify slow processing visibility |

---

# 24. Operator Dashboard

The dashboard is designed around operator visibility.

The main dashboard shows:

```text
System Health
      │
      ├── Waiting
      ├── Processing
      ├── Completed
      ├── Dead
      ├── Workers
      └── Oldest Waiting

Worker Health
      │
      ├── Worker State
      ├── Heartbeat
      └── Restart Count

Audit History
      │
      ├── Job Events
      ├── Worker Events
      └── Release Events

Release Management
      │
      ├── Current Release
      ├── Release History
      └── Rollback

Failure Lab
      │
      ├── Normal Job
      ├── Job Failure
      ├── Worker Crash
      └── Slow Worker
```

---

# 25. Core Reliability Requirements

The current implementation covers the following core reliability requirements:

| Requirement | Status |
|---|---|
| R-01 — Accepted work survives failure | Implemented |
| R-02 — Every job has a visible outcome | Implemented |
| R-03 — Duplicate delivery is detectable | Implemented |
| R-04 — Retries and restarts are bounded | Implemented |
| R-05 — Recent history can be reconstructed | Implemented |
| R-06 — Releases can be rolled back in one action | Implemented |

---

# 26. Current Scope and Limitations

NEXUS focuses primarily on reliable local job processing.

The implemented system focuses on:

- Durable accepted work
- Explicit job outcomes
- Duplicate detection
- Bounded retries
- Worker recovery
- Worker health
- Audit history
- Release rollback
- Operator visibility
- Deliberate failure testing

The following areas are outside the current implementation scope:

- Distributed multi-machine deployment
- External dependency outage simulation
- Cache disagreement detection
- Advanced ordering semantics
- Full release-to-behaviour correlation
- Advanced belief/explanation subsystem

These limitations are intentionally documented so that implemented and
non-implemented behaviour are clearly distinguished.

---

# 27. Quick Evaluator Demonstration

For a short demonstration, use the following sequence.

## Demo 1 — Normal Job

```text
Normal Job
    ↓
PROCESSING
    ↓
COMPLETED
```

## Demo 2 — Retry

```text
Job Failure
    ↓
RETRY_WAIT
    ↓
Multiple Attempts
    ↓
DEAD
```

## Demo 3 — Worker Crash Recovery

```text
Worker Crash
    ↓
Worker Stops
    ↓
Manager Detects Failure
    ↓
Worker Restarts
    ↓
Job Recovered
    ↓
Job Continues
```

## Demo 4 — Release Rollback

```text
v1
 ↓
v2
 ↓
Rollback
 ↓
v1
```

## Demo 5 — Operator Dashboard

Show:

```text
System Health
Waiting
Processing
Completed
Dead
Workers
Oldest Waiting
Audit History
Release History
Failure Lab
```

---

# 28. Stopping NEXUS

Stop the FastAPI server with:

```text
CTRL + C
```

Stop the worker manager with:

```text
CTRL + C
```

---


- [ ] NEXUS starts successfully
- [ ] FastAPI starts successfully
- [ ] Worker manager starts successfully
- [ ] Dashboard opens
- [ ] Health endpoint works
- [ ] Swagger documentation works
- [ ] Normal jobs complete
- [ ] Failed jobs retry
- [ ] Retry limits work
- [ ] Failed jobs eventually become DEAD
- [ ] Worker crashes are detected
- [ ] Workers restart
- [ ] Stuck jobs are recovered
- [ ] Worker restart limits work
- [ ] Duplicate jobs are rejected
- [ ] Persistent state survives API restart
- [ ] Slow jobs are visible
- [ ] Audit history works
- [ ] Event search works
- [ ] Event filters work
- [ ] Oldest Waiting works
- [ ] Releases can be deployed
- [ ] Releases can be rolled back
- [ ] Failure simulations work
- [ ] Dashboard updates correctly

---
