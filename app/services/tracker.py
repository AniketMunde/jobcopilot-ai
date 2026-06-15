from __future__ import annotations
from sqlalchemy.orm import Session
from app.core.database import ApplicationRecord
from app.models.schemas import MatchResult


def save_application(db: Session, match: MatchResult, status: str = "saved", notes: str = "") -> ApplicationRecord:
    record = ApplicationRecord(
        job_id=match.job.id,
        title=match.job.title,
        company=match.job.company,
        location=match.job.location,
        url=match.job.url,
        fit_score=match.fit_score,
        status=status,
        notes=notes,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_applications(db: Session) -> list[ApplicationRecord]:
    return db.query(ApplicationRecord).order_by(ApplicationRecord.created_at.desc()).all()
