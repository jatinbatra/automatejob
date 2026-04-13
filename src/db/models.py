from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String(50), nullable=False)  # greenhouse, lever, linkedin, etc.
    company = Column(String(200), nullable=False)
    title = Column(String(300), nullable=False)
    url = Column(String(500), nullable=False, unique=True)
    description = Column(Text)
    location = Column(String(200))
    posted_at = Column(DateTime)
    visa_score = Column(Float, default=0.0)  # 0.0 = no sponsorship, 1.0 = definitely sponsors
    role_score = Column(Float, default=0.0)  # 0.0 = bad match, 1.0 = perfect PM role
    status = Column(String(20), default="new")  # new, filtered, applied, skipped, error
    discovered_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    external_id = Column(String(200))  # ID from the source platform

    applications = relationship("Application", back_populates="job")

    def __repr__(self):
        return f"<Job {self.company} - {self.title} ({self.source})>"


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    applied_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    cover_letter_used = Column(Text)
    answers_json = Column(Text)  # JSON string of Q&A pairs submitted
    status = Column(String(20), default="submitted")  # submitted, confirmed, error
    error_msg = Column(Text)

    job = relationship("Job", back_populates="applications")

    def __repr__(self):
        return f"<Application job_id={self.job_id} status={self.status}>"


class Log(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    level = Column(String(20), default="INFO")  # DEBUG, INFO, WARNING, ERROR
    message = Column(Text, nullable=False)
    source = Column(String(100))  # which module generated the log
