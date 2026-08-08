from sqlalchemy.orm import Session

from ..models import Event


def record_event(
    db: Session,
    event_type: str,
    entity_type: str,
    entity_id: str | None,
    message: str,
    reason: str | None = None
):
    event = Event(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        message=message,
        reason=reason
    )

    db.add(event)
    db.commit()

    return event