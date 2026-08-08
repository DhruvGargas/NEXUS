from sqlalchemy import Column, String, Text, Integer, DateTime
from datetime import datetime

from .database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_key=True, index=True)
    type = Column(String, nullable=False)
    payload = Column(Text, nullable=False)

    status = Column(String, default="PENDING", nullable=False)

    attempts = Column(Integer, default=0)
    worker_id = Column(String, nullable=True)

    last_error = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # Time after which a failed job can be retried
    next_retry_at = Column(DateTime, nullable=True)

class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, autoincrement=True)

    timestamp = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    event_type = Column(
        String,
        nullable=False
    )

    entity_type = Column(
        String,
        nullable=False
    )

    entity_id = Column(
        String,
        nullable=True
    )

    message = Column(
        Text,
        nullable=False
    )

    reason = Column(
        Text,
        nullable=True
    )
class Worker(Base):
    __tablename__ = "workers"

    id = Column(String, primary_key=True)

    status = Column(
        String,
        default="STARTING",
        nullable=False
    )

    restart_count = Column(
        Integer,
        default=0
    )

    last_heartbeat = Column(
        DateTime,
        nullable=True
    )

    started_at = Column(
        DateTime,
        nullable=True
    )

    last_error = Column(
        Text,
        nullable=True
    )
# ==================================================
# RELEASE MODEL
# ==================================================

class Release(Base):
    __tablename__ = "releases"

    id = Column(String, primary_key=True, index=True)

    version = Column(
        String,
        nullable=False
    )

    rollback_to = Column(
        String,
        nullable=True
    )

    status = Column(
        String,
        default="DEPLOYED",
        nullable=False
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )

    rolled_back_at = Column(
        DateTime,
        nullable=True
    )

    rollback_reason = Column(
        Text,
        nullable=True
    )