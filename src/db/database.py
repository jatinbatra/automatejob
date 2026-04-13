import json
import os
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .models import Application, Base, Job, Log

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "automatejob.db")


def get_engine(db_path=None):
    path = db_path or DB_PATH
    return create_engine(f"sqlite:///{path}", echo=False)


def init_db(db_path=None):
    engine = get_engine(db_path)
    Base.metadata.create_all(engine)
    return engine


def get_session(engine=None):
    if engine is None:
        engine = get_engine()
    Session = sessionmaker(bind=engine)
    return Session()


def job_exists(session, url):
    """Check if a job with this URL already exists."""
    return session.query(Job).filter_by(url=url).first() is not None


def save_job(session, job_data: dict) -> Job:
    """Save a new job to the database. Returns the Job or None if duplicate."""
    if job_exists(session, job_data["url"]):
        return None
    job = Job(**job_data)
    session.add(job)
    session.commit()
    return job


def save_application(session, job_id: int, cover_letter: str = None,
                     answers: dict = None, status: str = "submitted",
                     error_msg: str = None) -> Application:
    """Record an application attempt."""
    app = Application(
        job_id=job_id,
        cover_letter_used=cover_letter,
        answers_json=json.dumps(answers) if answers else None,
        status=status,
        error_msg=error_msg,
    )
    session.add(app)
    # Update job status
    job = session.query(Job).get(job_id)
    if job:
        job.status = "applied" if status == "submitted" else "error"
    session.commit()
    return app


def log_event(session, message: str, level: str = "INFO", source: str = None):
    """Write a log entry."""
    entry = Log(message=message, level=level, source=source)
    session.add(entry)
    session.commit()


def get_new_jobs(session, limit=50):
    """Get jobs that haven't been applied to or skipped yet."""
    return (
        session.query(Job)
        .filter(Job.status == "filtered")
        .order_by(Job.discovered_at.desc())
        .limit(limit)
        .all()
    )


def get_recent_applications(session, limit=50):
    """Get recent applications for the dashboard."""
    return (
        session.query(Application)
        .order_by(Application.applied_at.desc())
        .limit(limit)
        .all()
    )


def get_stats(session):
    """Get summary stats for the dashboard."""
    total_jobs = session.query(Job).count()
    total_applied = session.query(Job).filter_by(status="applied").count()
    total_skipped = session.query(Job).filter_by(status="skipped").count()
    total_errors = session.query(Application).filter_by(status="error").count()
    return {
        "total_jobs_found": total_jobs,
        "total_applied": total_applied,
        "total_skipped": total_skipped,
        "total_errors": total_errors,
    }
