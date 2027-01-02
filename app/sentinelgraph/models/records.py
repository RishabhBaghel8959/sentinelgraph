from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from sentinelgraph.models.user import Base, utc_now


class TransactionRecord(Base):
    __tablename__ = "transaction_records"
    __table_args__ = (
        UniqueConstraint("transaction_id", name="uq_transaction_records_transaction_id"),
        Index("ix_transaction_records_timestamp", "timestamp"),
        Index("ix_transaction_records_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[str] = mapped_column(String(128), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sender_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    receiver_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    created_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (
        UniqueConstraint("transaction_record_id", name="uq_risk_assessment_transaction"),
        Index("ix_risk_assessments_created_at", "created_at"),
        Index("ix_risk_assessments_decision", "decision"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_record_id: Mapped[int] = mapped_column(
        ForeignKey("transaction_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assessed_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    model_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_band: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    signals: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False, default=list)
    decision: Mapped[str] = mapped_column(String(64), nullable=False)
    drift_alert: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    drift_status: Mapped[str] = mapped_column(String(32), nullable=False)
    drifted_features: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    drift_sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    drift_max_psi: Mapped[float | None] = mapped_column(Float, nullable=True)
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_created_at", "created_at"),
        Index("ix_audit_events_action", "action"),
        Index("ix_audit_events_actor", "actor_user_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    details: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class InvestigationCase(Base):
    __tablename__ = "investigation_cases"
    __table_args__ = (
        UniqueConstraint(
            "transaction_record_id",
            name="uq_investigation_case_transaction",
        ),
        UniqueConstraint("case_number", name="uq_investigation_case_number"),
        Index("ix_investigation_cases_status_priority", "status", "priority"),
        Index("ix_investigation_cases_assignee_status", "assigned_to_user_id", "status"),
        Index("ix_investigation_cases_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_number: Mapped[str] = mapped_column(String(32), nullable=False)
    transaction_record_id: Mapped[int] = mapped_column(
        ForeignKey("transaction_records.id", ondelete="RESTRICT"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    resolution_outcome: Mapped[str | None] = mapped_column(String(24), nullable=True)
    assigned_to_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    created_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    resolved_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class CaseNote(Base):
    __tablename__ = "case_notes"
    __table_args__ = (Index("ix_case_notes_case_created", "case_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(
        ForeignKey("investigation_cases.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    note_type: Mapped[str] = mapped_column(String(24), nullable=False, default="comment")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
