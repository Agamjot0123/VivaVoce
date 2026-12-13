"""VivaVoce tables — Spec 3 §3 (migration 0002_vivas), plus D17 clock columns and D33 indexes."""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IdMixin, JSONType, TimestampMixin, utcnow


class RepoSnapshot(IdMixin, Base):
    __tablename__ = "repo_snapshots"
    owner: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    default_branch: Mapped[str] = mapped_column(String(100))
    commit_sha: Mapped[str] = mapped_column(String(40))
    description: Mapped[str | None] = mapped_column(Text)
    stars: Mapped[int | None] = mapped_column(Integer)
    languages: Mapped[dict] = mapped_column(JSONType, default=dict)
    commit_count: Mapped[int | None] = mapped_column(Integer)
    contributors: Mapped[list] = mapped_column(JSONType, default=list)
    files_read: Mapped[int] = mapped_column(Integer, default=0)
    bytes_read: Mapped[int] = mapped_column(Integer, default=0)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (UniqueConstraint("owner", "name", "commit_sha"),)


class RepoFile(IdMixin, Base):
    __tablename__ = "repo_files"
    snapshot_id: Mapped[str] = mapped_column(String(36), ForeignKey("repo_snapshots.id", ondelete="CASCADE"))
    path: Mapped[str] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(String(32))
    bytes: Mapped[int] = mapped_column(Integer)
    line_count: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    symbols: Mapped[list] = mapped_column(JSONType, default=list)
    priority: Mapped[int] = mapped_column(SmallInteger)

    __table_args__ = (Index("ix_repo_files_snapshot", "snapshot_id", "priority"),)


class Viva(IdMixin, TimestampMixin, Base):
    __tablename__ = "vivas"
    code: Mapped[str] = mapped_column(String(16), unique=True)
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"))
    mode: Mapped[str] = mapped_column(String(8))                      # exam | practice
    language: Mapped[str] = mapped_column(String(12), default="en", server_default="en")   # en | hinglish (S3)
    status: Mapped[str] = mapped_column(String(16), default="preparing")
    repo_url: Mapped[str] = mapped_column(Text)
    github_username: Mapped[str | None] = mapped_column(String(39))
    snapshot_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("repo_snapshots.id"))
    report_document_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("documents.id"))
    report_sections: Mapped[list] = mapped_column(JSONType, default=list)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    clock_seconds_used: Mapped[int] = mapped_column(Integer, default=0)
    total_score: Mapped[int | None] = mapped_column(SmallInteger)
    band: Mapped[str | None] = mapped_column(String(32))
    criterion_scores: Mapped[dict | None] = mapped_column(JSONType)
    revision_items: Mapped[list | None] = mapped_column(JSONType)
    last_job_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("jobs.id"))
    is_quick: Mapped[bool] = mapped_column(Boolean, default=False)
    # D17: clock state
    last_tick_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assessing: Mapped[bool] = mapped_column(Boolean, default=False)

    __table_args__ = (Index("ix_vivas_student", "student_id", "created_at"),)


class Question(IdMixin, Base):
    __tablename__ = "questions"
    viva_id: Mapped[str] = mapped_column(String(36), ForeignKey("vivas.id", ondelete="CASCADE"))
    ordinal: Mapped[int] = mapped_column(SmallInteger)
    parent_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("questions.id"))
    category: Mapped[str] = mapped_column(String(12))
    text: Mapped[str] = mapped_column(Text)
    source_kind: Mapped[str] = mapped_column(String(8))               # code | report
    source_path: Mapped[str | None] = mapped_column(Text)
    source_start: Mapped[int | None] = mapped_column(Integer)
    source_end: Mapped[int | None] = mapped_column(Integer)
    source_page: Mapped[int | None] = mapped_column(Integer)
    source_quote: Mapped[str] = mapped_column(Text)
    key_points: Mapped[list] = mapped_column(JSONType)
    hint: Mapped[str | None] = mapped_column(Text)
    audio_document_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("documents.id"))
    status: Mapped[str] = mapped_column(String(12), default="pending")
    # D68: an instructor's mark (0–4) replaces the computed one; the reason is shown to the student
    override_score: Mapped[int | None] = mapped_column(SmallInteger)
    override_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (Index("ix_questions_viva", "viva_id", "ordinal"),)


class Answer(IdMixin, Base):
    __tablename__ = "answers"
    question_id: Mapped[str] = mapped_column(String(36), ForeignKey("questions.id", ondelete="CASCADE"))
    audio_document_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("documents.id"))
    typed: Mapped[bool] = mapped_column(Boolean, default=False)
    transcript: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    asr_provider: Mapped[str | None] = mapped_column(String(16))
    classification: Mapped[str | None] = mapped_column(String(10))
    covered: Mapped[list] = mapped_column(JSONType, default=list)
    score: Mapped[int | None] = mapped_column(SmallInteger)
    feedback: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (Index("ix_answers_question", "question_id"),)
