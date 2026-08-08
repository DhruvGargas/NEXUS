import time
import subprocess
import sys

from datetime import datetime

from ..database import SessionLocal
from ..models import Worker
from ..core.events import record_event


WORKER_ID = "worker-1"

MAX_RESTARTS = 5

HEARTBEAT_TIMEOUT = 10

CHECK_INTERVAL = 3

STARTUP_GRACE_PERIOD = 5


def start_worker():

    print(f"[MANAGER] Starting {WORKER_ID}...")

    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "app.workers.worker"
        ]
    )


def get_worker():

    db = SessionLocal()

    try:
        return (
            db.query(Worker)
            .filter(Worker.id == WORKER_ID)
            .first()
        )

    finally:
        db.close()


def disable_worker(reason):

    db = SessionLocal()

    try:

        worker = (
            db.query(Worker)
            .filter(Worker.id == WORKER_ID)
            .first()
        )

        if worker:

            worker.status = "DISABLED"
            worker.last_error = reason

            db.commit()

            record_event(
                db=db,
                event_type="WORKER_DISABLED",
                entity_type="WORKER",
                entity_id=WORKER_ID,
                message="Worker disabled",
                reason=reason
            )

    finally:
        db.close()


def record_restart(count):

    db = SessionLocal()

    try:

        worker = (
            db.query(Worker)
            .filter(Worker.id == WORKER_ID)
            .first()
        )

        if worker:

            worker.restart_count = count
            worker.status = "RESTARTING"

            db.commit()

            record_event(
                db=db,
                event_type="WORKER_RESTARTED",
                entity_type="WORKER",
                entity_id=WORKER_ID,
                message=(
                    f"Worker restarted "
                    f"({count}/{MAX_RESTARTS})"
                )
            )

    finally:
        db.close()


def manager_loop():

    process = None

    # Number of crashes/restarts
    restart_count = 0

    worker_start_time = None

    print("[MANAGER] Worker manager started.")

    while True:

        # ==========================================
        # START / RESTART WORKER
        # ==========================================

        if process is None:

            # Allow the worker to start one final time
            # so it can mark a max-attempt job DEAD.
            if restart_count > MAX_RESTARTS:

                disable_worker(
                    "Maximum worker restart limit reached"
                )

                print(
                    "[MANAGER] Worker disabled."
                )

                break

            process = start_worker()

            worker_start_time = time.time()

            # Count this as a restart only after
            # the initial worker launch.
            if restart_count > 0:

                record_restart(
                    restart_count
                )

            time.sleep(2)

        # ==========================================
        # PROCESS DIED
        # ==========================================

        if process.poll() is not None:

            print(
                f"[MANAGER] "
                f"{WORKER_ID} process stopped."
            )

            process = None

            restart_count += 1

            time.sleep(
                min(
                    2 ** restart_count,
                    10
                )
            )

            continue

        # ==========================================
        # STARTUP GRACE PERIOD
        # ==========================================

        if worker_start_time:

            age = (
                time.time()
                - worker_start_time
            )

            if age < STARTUP_GRACE_PERIOD:

                time.sleep(CHECK_INTERVAL)

                continue

        # ==========================================
        # HEARTBEAT CHECK
        # ==========================================

        worker = get_worker()

        if worker is None:

            time.sleep(CHECK_INTERVAL)

            continue

        if worker.last_heartbeat:

            heartbeat_age = (
                datetime.utcnow()
                - worker.last_heartbeat
            ).total_seconds()

            if heartbeat_age > HEARTBEAT_TIMEOUT:

                print(
                    f"[MANAGER] "
                    f"{WORKER_ID} heartbeat timed out."
                )

                process.terminate()

                try:
                    process.wait(timeout=5)

                except subprocess.TimeoutExpired:
                    process.kill()

                process = None

                restart_count += 1

                time.sleep(
                    min(
                        2 ** restart_count,
                        10
                    )
                )

                continue

        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":

    manager_loop()