from collections.abc import Sequence
from datetime import datetime

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from sentinelgraph.api.auth_dependencies import get_current_user, require_roles
from sentinelgraph.api.schemas import (
    AuditEventListResponse,
    AuditEventOut,
    BatchScoreRequest,
    BatchScoreResponse,
    ScoreResult,
    TransactionDetailResponse,
    TransactionHistoryItem,
    TransactionHistoryResponse,
    TransactionInput,
    TransactionSummaryResponse,
)
from sentinelgraph.core.audit import record_audit_event
from sentinelgraph.core.database import get_db
from sentinelgraph.models.predictor import ModelNotAvailableError, OutOfOrderEventError
from sentinelgraph.models.records import AuditEvent, RiskAssessment, TransactionRecord
from sentinelgraph.models.user import User

router = APIRouter(prefix="/api/v1", tags=["risk scoring"])


def _history_item(
    transaction: TransactionRecord,
    assessment: RiskAssessment,
) -> TransactionHistoryItem:
    return TransactionHistoryItem(
        id=transaction.id,
        transaction_id=transaction.transaction_id,
        timestamp=transaction.timestamp,
        sender_id=transaction.sender_id,
        receiver_id=transaction.receiver_id,
        amount=transaction.amount,
        created_by_user_id=transaction.created_by_user_id,
        created_at=transaction.created_at,
        risk_score=assessment.risk_score,
        risk_band=assessment.risk_band,
        threshold=assessment.threshold,
        decision=assessment.decision,
        drift_alert=assessment.drift_alert,
        drift_status=assessment.drift_status,
        drifted_features=assessment.drifted_features,
        drift_sample_count=assessment.drift_sample_count,
        drift_max_psi=assessment.drift_max_psi,
        review_reason=assessment.review_reason,
        model_version=assessment.model_version,
    )


def _score(
    request: Request,
    items: list[TransactionInput],
    current_user: User,
    db: Session,
) -> list[ScoreResult]:
    if len(items) > request.app.state.settings.max_batch_size:
        raise HTTPException(status_code=413, detail="Batch exceeds configured limit")

    transaction_ids = [item.transaction_id for item in items]
    if len(transaction_ids) != len(set(transaction_ids)):
        raise HTTPException(
            status_code=409,
            detail="A scoring batch cannot contain duplicate transaction IDs",
        )
    existing_ids = set(
        db.scalars(
            select(TransactionRecord.transaction_id).where(
                TransactionRecord.transaction_id.in_(transaction_ids)
            )
        ).all()
    )
    if existing_ids:
        duplicate = sorted(existing_ids)[0]
        raise HTTPException(
            status_code=409,
            detail=f"Transaction {duplicate} has already been scored and stored",
        )

    frame = pd.DataFrame([item.model_dump() for item in items])
    try:
        scored = request.app.state.predictor.score(frame)
    except ModelNotAvailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OutOfOrderEventError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    model_version = (
        request.app.state.predictor.artifact.get("version")
        if request.app.state.predictor.available
        else None
    )
    response_items: list[ScoreResult] = []
    try:
        for item, result in zip(items, scored, strict=True):
            transaction = TransactionRecord(
                transaction_id=item.transaction_id,
                timestamp=item.timestamp,
                sender_id=item.sender_id,
                receiver_id=item.receiver_id,
                amount=item.amount,
                created_by_user_id=current_user.id,
            )
            db.add(transaction)
            db.flush()
            assessment = RiskAssessment(
                transaction_record_id=transaction.id,
                assessed_by_user_id=current_user.id,
                model_version=model_version,
                risk_score=result["risk_score"],
                risk_band=result["risk_band"],
                threshold=result["threshold"],
                signals=result["signals"],
                decision=result["decision"],
                drift_alert=result["drift_alert"],
                drift_status=result["drift_status"],
                drifted_features=result["drifted_features"],
                drift_sample_count=result["drift_sample_count"],
                drift_max_psi=result["drift_max_psi"],
                review_reason=result["review_reason"],
            )
            db.add(assessment)
            record_audit_event(
                db,
                actor_user_id=current_user.id,
                action="transaction.scored",
                resource_type="transaction",
                resource_id=item.transaction_id,
                details={
                    "risk_score": result["risk_score"],
                    "risk_band": result["risk_band"],
                    "decision": result["decision"],
                    "drift_status": result["drift_status"],
                },
            )
            response_items.append(
                ScoreResult(transaction_id=item.transaction_id, **result)
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="One or more transaction IDs already exist",
        ) from exc
    return response_items


@router.post(
    "/score",
    response_model=ScoreResult,
    dependencies=[Depends(require_roles("admin", "analyst"))],
)
def score_transaction(
    item: TransactionInput,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ScoreResult:
    return _score(request, [item], current_user, db)[0]


@router.post(
    "/score/batch",
    response_model=BatchScoreResponse,
    dependencies=[Depends(require_roles("admin", "analyst"))],
)
def score_batch(
    payload: BatchScoreRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BatchScoreResponse:
    results = _score(request, payload.transactions, current_user, db)
    return BatchScoreResponse(results=results, count=len(results))


@router.get(
    "/model",
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def model_status(request: Request) -> dict:
    predictor = request.app.state.predictor
    return {
        "available": predictor.available,
        "version": predictor.artifact.get("version") if predictor.available else None,
        "metrics": predictor.artifact.get("metrics") if predictor.available else None,
        "drift_monitoring": {
            "available": predictor.drift_monitor_available,
            "method": "population_stability_index",
            "threshold": predictor.drift_threshold,
            "window_size": predictor.drift_window_size,
            "minimum_samples": predictor.drift_min_samples,
        },
    }


@router.get(
    "/transactions/summary",
    response_model=TransactionSummaryResponse,
    dependencies=[Depends(require_roles("admin", "analyst"))],
)
def transaction_summary(db: Session = Depends(get_db)) -> TransactionSummaryResponse:
    total = db.scalar(select(func.count()).select_from(TransactionRecord)) or 0
    rows = db.execute(
        select(RiskAssessment.risk_band, func.count(RiskAssessment.id)).group_by(
            RiskAssessment.risk_band
        )
    ).all()
    counts = {str(band): int(count) for band, count in rows}
    review_count = db.scalar(
        select(func.count()).select_from(RiskAssessment).where(
            RiskAssessment.decision != "no_flag"
        )
    ) or 0
    drift_count = db.scalar(
        select(func.count()).select_from(RiskAssessment).where(
            RiskAssessment.drift_alert.is_(True)
        )
    ) or 0
    return TransactionSummaryResponse(
        total_transactions=int(total),
        high_risk=counts.get("high", 0),
        medium_risk=counts.get("medium", 0),
        low_risk=counts.get("low", 0),
        review_recommended=int(review_count),
        drift_alerts=int(drift_count),
    )


@router.get(
    "/transactions",
    response_model=TransactionHistoryResponse,
    dependencies=[Depends(require_roles("admin", "analyst"))],
)
def list_transactions(
    risk_band: str | None = None,
    decision: str | None = None,
    transaction_id: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> TransactionHistoryResponse:
    if skip < 0:
        raise HTTPException(status_code=422, detail="skip must be zero or greater")
    limit = min(max(limit, 1), 200)
    if risk_band is not None and risk_band not in {"low", "medium", "high"}:
        raise HTTPException(status_code=422, detail="risk_band must be low, medium, or high")
    for date_filter in (from_date, to_date):
        if date_filter is not None and (
            date_filter.tzinfo is None or date_filter.utcoffset() is None
        ):
            raise HTTPException(
                status_code=422,
                detail="Date filters must include a timezone offset",
            )
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=422, detail="from_date must be before to_date")

    statement = (
        select(TransactionRecord, RiskAssessment)
        .join(RiskAssessment, RiskAssessment.transaction_record_id == TransactionRecord.id)
    )
    count_statement = (
        select(func.count(TransactionRecord.id))
        .select_from(TransactionRecord)
        .join(RiskAssessment, RiskAssessment.transaction_record_id == TransactionRecord.id)
    )
    filters = []
    if risk_band:
        filters.append(RiskAssessment.risk_band == risk_band)
    if decision:
        filters.append(RiskAssessment.decision == decision)
    if transaction_id:
        filters.append(TransactionRecord.transaction_id.ilike(f"%{transaction_id}%"))
    if from_date:
        filters.append(TransactionRecord.timestamp >= from_date)
    if to_date:
        filters.append(TransactionRecord.timestamp <= to_date)
    if filters:
        statement = statement.where(*filters)
        count_statement = count_statement.where(*filters)

    total = int(db.scalar(count_statement) or 0)
    rows = db.execute(
        statement.order_by(TransactionRecord.timestamp.desc(), TransactionRecord.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    items = [_history_item(transaction, assessment) for transaction, assessment in rows]
    return TransactionHistoryResponse(items=items, total=total, skip=skip, limit=limit)


@router.get(
    "/transactions/{transaction_id}",
    response_model=TransactionDetailResponse,
    dependencies=[Depends(require_roles("admin", "analyst"))],
)
def get_transaction(
    transaction_id: str,
    db: Session = Depends(get_db),
) -> TransactionDetailResponse:
    row = db.execute(
        select(TransactionRecord, RiskAssessment)
        .join(RiskAssessment, RiskAssessment.transaction_record_id == TransactionRecord.id)
        .where(TransactionRecord.transaction_id == transaction_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    transaction, assessment = row
    return TransactionDetailResponse(
        transaction=_history_item(transaction, assessment),
        signals=assessment.signals,
    )


@router.get(
    "/audit-events",
    response_model=AuditEventListResponse,
    dependencies=[Depends(require_roles("admin"))],
)
def list_audit_events(
    action: str | None = None,
    actor_user_id: int | None = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> AuditEventListResponse:
    if skip < 0:
        raise HTTPException(status_code=422, detail="skip must be zero or greater")
    limit = min(max(limit, 1), 200)
    statement = select(AuditEvent)
    count_statement = select(func.count()).select_from(AuditEvent)
    filters = []
    if action:
        filters.append(AuditEvent.action == action)
    if actor_user_id is not None:
        filters.append(AuditEvent.actor_user_id == actor_user_id)
    if filters:
        statement = statement.where(*filters)
        count_statement = count_statement.where(*filters)

    total = int(db.scalar(count_statement) or 0)
    events: Sequence[AuditEvent] = db.scalars(
        statement.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    return AuditEventListResponse(
        items=[AuditEventOut.model_validate(event) for event in events],
        total=total,
        skip=skip,
        limit=limit,
    )
