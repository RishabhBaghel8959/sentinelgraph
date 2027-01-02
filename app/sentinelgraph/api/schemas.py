from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("full_name must contain at least two characters")
        return normalized


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: Literal["admin", "analyst", "viewer"]
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"]
    expires_in: int
    user: UserPublic


class RoleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["admin", "analyst", "viewer"]


class ActiveUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool


class TransactionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_id: str = Field(min_length=1, max_length=128)
    timestamp: datetime
    sender_id: str = Field(min_length=1, max_length=128)
    receiver_id: str = Field(min_length=1, max_length=128)
    amount: float = Field(ge=0, allow_inf_nan=False)

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_include_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone offset")
        return value


class ScoreResult(BaseModel):
    transaction_id: str
    risk_score: float
    risk_band: str
    threshold: float
    signals: list[dict]
    decision: str
    drift_alert: bool | None
    drift_status: str
    drifted_features: list[str]
    drift_sample_count: int
    drift_max_psi: float | None
    review_reason: str | None


class BatchScoreRequest(BaseModel):
    transactions: list[TransactionInput] = Field(min_length=1)


class BatchScoreResponse(BaseModel):
    results: list[ScoreResult]
    count: int


class TransactionHistoryItem(BaseModel):
    id: int
    transaction_id: str
    timestamp: datetime
    sender_id: str
    receiver_id: str
    amount: float
    created_by_user_id: int
    created_at: datetime
    risk_score: float
    risk_band: str
    threshold: float
    decision: str
    drift_alert: bool | None
    drift_status: str
    drifted_features: list[str]
    drift_sample_count: int
    drift_max_psi: float | None
    review_reason: str | None
    model_version: str | None


class TransactionHistoryResponse(BaseModel):
    items: list[TransactionHistoryItem]
    total: int
    skip: int
    limit: int


class TransactionDetailResponse(BaseModel):
    transaction: TransactionHistoryItem
    signals: list[dict]


class TransactionSummaryResponse(BaseModel):
    total_transactions: int
    high_risk: int
    medium_risk: int
    low_risk: int
    review_recommended: int
    drift_alerts: int


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int | None
    action: str
    resource_type: str
    resource_id: str | None
    details: dict
    created_at: datetime


class AuditEventListResponse(BaseModel):
    items: list[AuditEventOut]
    total: int
    skip: int
    limit: int


class CaseCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_id: str = Field(min_length=1, max_length=128)
    title: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    priority: Literal["low", "medium", "high", "critical"] | None = None

    @field_validator("title", "description")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class CaseAssignmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assigned_to_user_id: int | None


class CaseStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["open", "in_progress", "resolved"]
    resolution_outcome: Literal["confirmed_fraud", "false_positive", "inconclusive"] | None = None


class CaseNoteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note_type: Literal["comment", "finding", "evidence_reference"] = "comment"
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def normalize_note_content(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Note content cannot be blank")
        return normalized


class CaseNoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    author_user_id: int
    note_type: Literal["comment", "finding", "evidence_reference"]
    content: str
    created_at: datetime


class CaseActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int | None
    action: str
    details: dict[str, object]
    created_at: datetime


class InvestigationCaseOut(BaseModel):
    id: int
    case_number: str
    transaction_id: str
    title: str
    description: str | None
    priority: Literal["low", "medium", "high", "critical"]
    status: Literal["open", "in_progress", "resolved"]
    resolution_outcome: Literal["confirmed_fraud", "false_positive", "inconclusive"] | None
    assigned_to_user_id: int | None
    assigned_to_name: str | None
    created_by_user_id: int
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    risk_score: float
    risk_band: Literal["low", "medium", "high"]
    amount: float


class InvestigationCaseListResponse(BaseModel):
    items: list[InvestigationCaseOut]
    total: int
    skip: int
    limit: int


class InvestigationCaseDetailResponse(BaseModel):
    case: InvestigationCaseOut
    notes: list[CaseNoteOut]
    activity: list[CaseActivityOut]


class InvestigationCaseSummaryResponse(BaseModel):
    total_cases: int
    open_cases: int
    in_progress_cases: int
    resolved_cases: int
    high_priority: int
    unassigned_cases: int
