import time
import json
import os
import threading

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import Job, Worker
from ..core.events import record_event


WORKER_ID = "worker-1"

MAX_RETRIES = 5
BASE_RETRY_DELAY = 2
HEARTBEAT_INTERVAL = 3


# ==================================================
# WORKER REGISTRATION
# ==================================================

def register_worker():

    db = SessionLocal()

    try:

        worker = (
            db.query(Worker)
            .filter(Worker.id == WORKER_ID)
            .first()
        )

        if worker is None:

            worker = Worker(
                id=WORKER_ID,
                status="RUNNING",
                restart_count=0,
                last_heartbeat=datetime.utcnow(),
                started_at=datetime.utcnow()
            )

            db.add(worker)

        else:

            worker.status = "RUNNING"
            worker.last_heartbeat = datetime.utcnow()
            worker.started_at = datetime.utcnow()
            worker.last_error = None

        db.commit()

        print(f"[{WORKER_ID}] Registered successfully.")

    finally:
        db.close()


# ==================================================
# HEARTBEAT
# ==================================================

def heartbeat_loop():

    while True:

        db = SessionLocal()

        try:

            worker = (
                db.query(Worker)
                .filter(Worker.id == WORKER_ID)
                .first()
            )

            if worker:

                worker.last_heartbeat = datetime.utcnow()
                worker.status = "RUNNING"

                db.commit()

                print(f"[{WORKER_ID}] heartbeat")

        except Exception as error:

            db.rollback()
            print(f"[{WORKER_ID}] heartbeat error: {error}")

        finally:

            db.close()

        time.sleep(HEARTBEAT_INTERVAL)


# ==================================================
# PROCESS JOB
# ==================================================

def process_job(job: Job):

    print(f"[{WORKER_ID}] Processing job: {job.id}")

    payload = json.loads(job.payload)

    # Intentional worker crash
    if payload.get("crash_worker") is True:

        print(f"[{WORKER_ID}] CRASHING INTENTIONALLY!")

        os._exit(1)

    # Intentional job failure
    if payload.get("fail") is True:

        raise RuntimeError("Intentional worker failure")

    # Intentional slow job
    if payload.get("slow") is True:

        print(f"[{WORKER_ID}] Slow job started")

        time.sleep(15)

    else:

        time.sleep(2)

    print(
        f"[{WORKER_ID}] Job {job.id} "
        f"processed successfully"
    )


# ==================================================
# RETRY BACKOFF
# ==================================================

def calculate_retry_delay(attempt):

    return BASE_RETRY_DELAY * (2 ** (attempt - 1))


# ==================================================
# CLAIM JOB
# ==================================================

def claim_job(db: Session):

    job = (
        db.query(Job)
        .filter(Job.status == "PENDING")
        .order_by(Job.created_at.asc())
        .first()
    )

    if not job:
        return None

    updated = (
        db.query(Job)
        .filter(
            Job.id == job.id,
            Job.status == "PENDING"
        )
        .update(
            {
                Job.status: "PROCESSING",
                Job.worker_id: WORKER_ID,
                Job.attempts: Job.attempts + 1
            },
            synchronize_session=False
        )
    )

    if updated != 1:

        db.rollback()
        return None

    db.commit()

    return (
        db.query(Job)
        .filter(Job.id == job.id)
        .first()
    )


# ==================================================
# HANDLE FAILURE
# ==================================================

def handle_failure(db, job, error):

    error_message = str(error)

    record_event(
        db=db,
        event_type="JOB_FAILED",
        entity_type="JOB",
        entity_id=job.id,
        message=f"Job failed on worker {WORKER_ID}",
        reason=error_message
    )

    if job.attempts >= MAX_RETRIES:

        job.status = "DEAD"
        job.last_error = error_message
        job.next_retry_at = None

        db.commit()

        record_event(
            db=db,
            event_type="JOB_DEAD",
            entity_type="JOB",
            entity_id=job.id,
            message=f"Job reached maximum retry limit",
            reason=error_message
        )

        print(
            f"[{WORKER_ID}] "
            f"Job {job.id} -> DEAD"
        )

    else:

        delay = calculate_retry_delay(job.attempts)

        job.status = "RETRY_WAIT"
        job.last_error = error_message
        job.next_retry_at = (
            datetime.utcnow()
            + timedelta(seconds=delay)
        )

        db.commit()

        record_event(
            db=db,
            event_type="JOB_RETRY",
            entity_type="JOB",
            entity_id=job.id,
            message=f"Retry scheduled in {delay} seconds",
            reason=error_message
        )

        print(
            f"[{WORKER_ID}] "
            f"Job {job.id} -> RETRY_WAIT "
            f"({delay}s)"
        )


# ==================================================
# READY RETRIES
# ==================================================

def move_ready_retries_to_pending(db):

    now = datetime.utcnow()

    jobs = (
        db.query(Job)
        .filter(
            Job.status == "RETRY_WAIT",
            Job.next_retry_at <= now
        )
        .all()
    )

    for job in jobs:

        job.status = "PENDING"
        job.next_retry_at = None

    if jobs:
        db.commit()


# ==================================================
# RECOVER CRASHED JOBS
# ==================================================

def recover_stuck_jobs():

    db = SessionLocal()

    try:

        jobs = (
            db.query(Job)
            .filter(
                Job.status == "PROCESSING",
                Job.worker_id == WORKER_ID
            )
            .all()
        )

        for job in jobs:

            # IMPORTANT:
            # Never allow crash recovery to exceed
            # the normal retry limit.

            if job.attempts >= MAX_RETRIES:

                job.status = "DEAD"
                job.worker_id = None
                job.next_retry_at = None

                job.last_error = (
                    "Worker crashed and maximum "
                    "attempt limit was reached"
                )

                record_event(
                    db=db,
                    event_type="JOB_DEAD",
                    entity_type="JOB",
                    entity_id=job.id,
                    message=(
                        "Job permanently stopped "
                        "after worker crash"
                    ),
                    reason=job.last_error
                )

                print(
                    f"[{WORKER_ID}] "
                    f"{job.id} -> DEAD"
                )

            else:

                job.status = "PENDING"
                job.worker_id = None

                record_event(
                    db=db,
                    event_type="JOB_RECOVERED",
                    entity_type="JOB",
                    entity_id=job.id,
                    message=(
                        "Job returned to queue "
                        "after worker restart"
                    )
                )

                print(
                    f"[{WORKER_ID}] "
                    f"Recovered {job.id}"
                )

        if jobs:
            db.commit()

    finally:
        db.close()


# ==================================================
# MAIN WORKER LOOP
# ==================================================

def worker_loop():

    register_worker()

    recover_stuck_jobs()

    heartbeat_thread = threading.Thread(
        target=heartbeat_loop,
        daemon=True
    )

    heartbeat_thread.start()

    print(f"[{WORKER_ID}] Worker started.")

    while True:

        db = SessionLocal()

        try:

            move_ready_retries_to_pending(db)

            job = claim_job(db)

            if not job:

                time.sleep(1)
                continue

            print(
                f"[{WORKER_ID}] "
                f"Job {job.id} claimed "
                f"(attempt {job.attempts}/{MAX_RETRIES})"
            )

            record_event(
                db=db,
                event_type="JOB_STARTED",
                entity_type="JOB",
                entity_id=job.id,
                message=(
                    f"Worker {WORKER_ID} "
                    f"started processing"
                )
            )

            try:

                process_job(job)

                job.status = "COMPLETED"
                job.last_error = None
                job.next_retry_at = None

                db.commit()

                record_event(
                    db=db,
                    event_type="JOB_COMPLETED",
                    entity_type="JOB",
                    entity_id=job.id,
                    message=(
                        f"Worker {WORKER_ID} "
                        f"completed job"
                    )
                )

                print(
                    f"[{WORKER_ID}] "
                    f"Job {job.id} -> COMPLETED"
                )

            except Exception as error:

                handle_failure(
                    db,
                    job,
                    error
                )

        except Exception as error:

            print(
                f"[{WORKER_ID}] "
                f"Unexpected error: {error}"
            )

            db.rollback()

        finally:

            db.close()


if __name__ == "__main__":
    worker_loop()