from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import HTMLResponse

from sqlalchemy.orm import Session

from datetime import datetime

import json
import os
import uuid

from .database import Base, engine, get_db
from .models import Job, Event, Worker, Release
from .schemas import JobCreate, JobResponse
from .core.events import record_event


# ==================================================
# APPLICATION
# ==================================================

app = FastAPI(
    title="NEXUS",
    description="Local Infrastructure Engineering Platform",
    version="1.0.0"
)


Base.metadata.create_all(bind=engine)


# ==================================================
# HEALTH
# ==================================================

@app.get("/health")
def health():

    return {
        "status": "healthy",
        "service": "NEXUS"
    }


# ==================================================
# DASHBOARD
# ==================================================

@app.get(
    "/dashboard",
    response_class=HTMLResponse
)
def dashboard():

    path = os.path.join(
        os.path.dirname(__file__),
        "dashboard.html"
    )

    if not os.path.exists(path):

        raise HTTPException(
            status_code=500,
            detail="dashboard.html not found"
        )

    with open(
        path,
        "r",
        encoding="utf-8"
    ) as file:

        return file.read()


# ==================================================
# JOBS
# ==================================================

@app.post(
    "/jobs",
    response_model=JobResponse
)
def create_job(
    job: JobCreate,
    db: Session = Depends(get_db)
):

    existing = (
        db.query(Job)
        .filter(Job.id == job.id)
        .first()
    )

    if existing:

        raise HTTPException(
            status_code=409,
            detail=f"Job '{job.id}' already exists"
        )

    new_job = Job(
        id=job.id,
        type=job.type,
        payload=json.dumps(job.payload),
        status="PENDING",
        attempts=0
    )

    db.add(new_job)

    db.commit()

    db.refresh(new_job)

    record_event(
        db=db,
        event_type="JOB_ACCEPTED",
        entity_type="JOB",
        entity_id=new_job.id,
        message=f"Job {new_job.id} accepted"
    )

    return {
        "id": new_job.id,
        "type": new_job.type,
        "payload": job.payload,
        "status": new_job.status,
        "attempts": new_job.attempts
    }


@app.get("/jobs")
def list_jobs(
    db: Session = Depends(get_db)
):

    jobs = (
        db.query(Job)
        .order_by(Job.created_at.desc())
        .all()
    )

    return [

        {
            "id": job.id,
            "type": job.type,
            "status": job.status,
            "attempts": job.attempts,
            "worker_id": job.worker_id,
            "last_error": job.last_error,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "next_retry_at": job.next_retry_at
        }

        for job in jobs
    ]


@app.get("/jobs/{job_id}")
def get_job(
    job_id: str,
    db: Session = Depends(get_db)
):

    job = (
        db.query(Job)
        .filter(Job.id == job_id)
        .first()
    )

    if not job:

        raise HTTPException(
            status_code=404,
            detail="Job not found"
        )

    return {

        "id": job.id,

        "type": job.type,

        "status": job.status,

        "attempts": job.attempts,

        "worker_id": job.worker_id,

        "last_error": job.last_error,

        "next_retry_at": job.next_retry_at,

        "created_at": job.created_at,

        "updated_at": job.updated_at
    }


# ==================================================
# EVENTS
# ==================================================

@app.get("/events")
def list_events(
    db: Session = Depends(get_db)
):

    events = (
        db.query(Event)
        .order_by(Event.timestamp.desc())
        .limit(100)
        .all()
    )

    return [

        {
            "id": event.id,
            "timestamp": event.timestamp,
            "event_type": event.event_type,
            "entity_type": event.entity_type,
            "entity_id": event.entity_id,
            "message": event.message,
            "reason": event.reason
        }

        for event in events
    ]


@app.get("/jobs/{job_id}/events")
def get_job_events(
    job_id: str,
    db: Session = Depends(get_db)
):

    events = (
        db.query(Event)
        .filter(
            Event.entity_id == job_id
        )
        .order_by(Event.timestamp.asc())
        .all()
    )

    return [

        {
            "id": event.id,
            "timestamp": event.timestamp,
            "event_type": event.event_type,
            "message": event.message,
            "reason": event.reason
        }

        for event in events
    ]


# ==================================================
# WORKERS
# ==================================================

@app.get("/workers")
def list_workers(
    db: Session = Depends(get_db)
):

    workers = (
        db.query(Worker)
        .all()
    )

    return [

        {
            "id": worker.id,
            "status": worker.status,
            "restart_count":
                worker.restart_count,
            "last_heartbeat":
                worker.last_heartbeat,
            "started_at":
                worker.started_at,
            "last_error":
                worker.last_error
        }

        for worker in workers
    ]


# ==================================================
# PLATFORM STATUS
# ==================================================

@app.get("/status")
def platform_status(
    db: Session = Depends(get_db)
):

    jobs = db.query(Job).all()

    workers = db.query(Worker).all()

    pending = 0
    processing = 0
    completed = 0
    dead = 0

    oldest_waiting = None

    for job in jobs:

        if job.status == "PENDING":

            pending += 1

            if (
                oldest_waiting is None
                or job.created_at < oldest_waiting
            ):

                oldest_waiting = job.created_at

        elif job.status == "PROCESSING":

            processing += 1

        elif job.status == "COMPLETED":

            completed += 1

        elif job.status == "DEAD":

            dead += 1

    now = datetime.utcnow()

    oldest_seconds = 0

    if oldest_waiting:

        oldest_seconds = int(
            (
                now - oldest_waiting
            ).total_seconds()
        )

    unhealthy_workers = []

    for worker in workers:

        if not worker.last_heartbeat:

            unhealthy_workers.append(worker.id)

            continue

        age = (
            now - worker.last_heartbeat
        ).total_seconds()

        if age > 10:

            unhealthy_workers.append(worker.id)

    healthy = (
        len(unhealthy_workers) == 0
        and dead == 0
    )

    if dead > 0:

        message = (
            f"{dead} job(s) are DEAD "
            "and require operator action."
        )

    elif unhealthy_workers:

        message = (
            "Worker heartbeat is stale: "
            + ", ".join(unhealthy_workers)
        )

    elif pending > 10:

        message = (
            f"Backlog is growing: "
            f"{pending} jobs waiting."
        )

    else:

        message = "NEXUS is operating normally."

    return {

        "healthy": healthy,

        "message": message,

        "jobs": {

            "pending": pending,

            "processing": processing,

            "completed": completed,

            "dead": dead,

            "oldest_waiting_seconds":
                oldest_seconds

        },

        "workers": [

            {
                "id": worker.id,
                "status": worker.status,
                "restart_count":
                    worker.restart_count,
                "last_heartbeat":
                    worker.last_heartbeat,
                "last_error":
                    worker.last_error
            }

            for worker in workers
        ]
    }


# ==================================================
# RELEASES
# ==================================================

@app.post("/releases")
def create_release(
    version: str,
    db: Session = Depends(get_db)
):

    # ----------------------------------------------
    # Check if same version already deployed
    # ----------------------------------------------

    existing = (
        db.query(Release)
        .filter(
            Release.version == version,
            Release.status == "DEPLOYED"
        )
        .first()
    )

    if existing:

        raise HTTPException(
            status_code=409,
            detail=(
                f"Version {version} "
                "is already deployed"
            )
        )

    # ----------------------------------------------
    # Find current release
    # ----------------------------------------------

    current = (
        db.query(Release)
        .filter(
            Release.status == "DEPLOYED"
        )
        .order_by(
            Release.created_at.desc()
        )
        .first()
    )

    previous_version = (
        current.version
        if current
        else None
    )

    # ----------------------------------------------
    # Create release
    # ----------------------------------------------

    release_id = (
        "release-"
        + uuid.uuid4().hex[:8]
    )

    release = Release(
        id=release_id,
        version=version,
        rollback_to=previous_version,
        status="DEPLOYED"
    )

    # ----------------------------------------------
    # Mark previous release inactive
    # ----------------------------------------------

    if current:

        current.status = "SUPERSEDED"

    db.add(release)

    db.commit()

    db.refresh(release)

    # ----------------------------------------------
    # Record event
    # ----------------------------------------------

    record_event(
        db=db,
        event_type="RELEASE_DEPLOYED",
        entity_type="RELEASE",
        entity_id=release.id,
        message=(
            f"Release {version} deployed. "
            f"Rollback target: "
            f"{previous_version or 'NONE'}"
        )
    )

    return {

        "id": release.id,

        "version": release.version,

        "status": release.status,

        "rollback_to":
            release.rollback_to,

        "rollback_available":
            release.rollback_to is not None
    }


# ==================================================
# LIST RELEASES
# ==================================================

@app.get("/releases")
def list_releases(
    db: Session = Depends(get_db)
):

    releases = (
        db.query(Release)
        .order_by(
            Release.created_at.desc()
        )
        .all()
    )

    return [

        {
            "id": release.id,

            "version":
                release.version,

            "rollback_to":
                release.rollback_to,

            "status":
                release.status,

            "created_at":
                release.created_at,

            "rolled_back_at":
                release.rolled_back_at,

            "rollback_reason":
                release.rollback_reason
        }

        for release in releases
    ]


# ==================================================
# ROLLBACK RELEASE — ONE ACTION
# ==================================================

@app.post(
    "/releases/{release_id}/rollback"
)
def rollback_release(
    release_id: str,
    db: Session = Depends(get_db)
):

    release = (
        db.query(Release)
        .filter(
            Release.id == release_id
        )
        .first()
    )

    if not release:

        raise HTTPException(
            status_code=404,
            detail="Release not found"
        )

    # ----------------------------------------------
    # Already rolled back
    # ----------------------------------------------

    if release.status == "ROLLED_BACK":

        raise HTTPException(
            status_code=409,
            detail="Release is already rolled back"
        )

    # ----------------------------------------------
    # No known rollback target
    # ----------------------------------------------

    if not release.rollback_to:

        raise HTTPException(
            status_code=409,
            detail=(
                "Rollback unavailable: "
                "no known previous version"
            )
        )

    # ----------------------------------------------
    # Find previous release
    # ----------------------------------------------

    previous = (
        db.query(Release)
        .filter(
            Release.version
            == release.rollback_to
        )
        .order_by(
            Release.created_at.desc()
        )
        .first()
    )

    if not previous:

        raise HTTPException(
            status_code=409,
            detail=(
                "Rollback target no longer exists"
            )
        )

    # ----------------------------------------------
    # Perform rollback
    # ----------------------------------------------

    release.status = "ROLLED_BACK"

    release.rolled_back_at = datetime.utcnow()

    release.rollback_reason = (
        "Operator initiated one-action rollback"
    )

    previous.status = "DEPLOYED"

    db.commit()

    # ----------------------------------------------
    # Record rollback
    # ----------------------------------------------

    record_event(
        db=db,
        event_type="RELEASE_ROLLED_BACK",
        entity_type="RELEASE",
        entity_id=release.id,
        message=(
            f"Release {release.version} "
            f"rolled back to "
            f"{previous.version}"
        ),
        reason=(
            "Operator initiated rollback"
        )
    )

    return {

        "success": True,

        "rolled_back_release":
            release.version,

        "restored_version":
            previous.version,

        "status":
            "ROLLED_BACK",

        "message": (
            f"Rollback complete: "
            f"{release.version} -> "
            f"{previous.version}"
        )
    }