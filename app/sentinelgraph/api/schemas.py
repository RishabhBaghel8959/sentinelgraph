from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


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
    prediction_reliable: bool | None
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
