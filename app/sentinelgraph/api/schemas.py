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
