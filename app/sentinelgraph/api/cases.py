from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Literal, cast
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from sentinelgraph.api.auth_dependencies import get_current_user, require_roles
from sentinelgraph.api.schemas import (
    CaseActivityOut,
    CaseAssignmentRequest,
    CaseCreateRequest,
    CaseNoteCreateRequest,
    CaseNoteOut,
    CaseStatusRequest,
    InvestigationCaseDetailResponse,
    InvestigationCaseListResponse,
    InvestigationCaseOut,
    InvestigationCaseSummaryResponse,
)
from sentinelgraph.core.audit import record_audit_event
from sentinelgraph.core.database import get_db
from sentinelgraph.models.records import (
    AuditEvent,
    CaseNote,
    InvestigationCase,
    RiskAssessment,
    TransactionRecord,
)
from sentinelgraph.models.user import User

router = APIRouter(prefix="/api/v1/cases", tags=["fraud investigations"])
ADMIN_ANALYST = ("admin", "analyst")


def _can_view_case(case: InvestigationCase, user: User) -> bool:
    return user.role == "admin" or case.assigned_to_user_id in (None, user.id)


def _require_case_view(case: InvestigationCase, user: User) -> None:
    if not _can_view_case(case, user):
        raise HTTPException(status_code=404, detail="Case not found")


def _case_out(
    case: InvestigationCase,
    transaction: TransactionRecord,
    assessment: RiskAssessment,
    assigned_user: User | None,
) -> InvestigationCaseOut:
    return InvestigationCaseOut(
        id=case.id,
        case_number=case.case_number,
        transaction_id=transaction.transaction_id,
        title=case.title,
        description=case.description,
        priority=cast(Literal["low", "medium", "high", "critical"], case.priority),
        status=cast(Literal["open", "in_progress", "resolved"], case.status),
        resolution_outcome=cast(
            Literal["confirmed_fraud", "false_positive", "inconclusive"] | None,
            case.resolution_outcome,
        ),
        assigned_to_user_id=case.assigned_to_user_id,
        assigned_to_name=assigned_user.full_name if assigned_user else None,
        created_by_user_id=case.created_by_user_id,
        created_at=case.created_at,
        updated_at=case.updated_at,
        resolved_at=case.resolved_at,
        risk_score=assessment.risk_score,
        risk_band=cast(Literal["low", "medium", "high"], assessment.risk_band),
        amount=transaction.amount,
    )


def _case_query():
    return (
        select(InvestigationCase, TransactionRecord, RiskAssessment, User)
        .join(
            TransactionRecord,
            TransactionRecord.id == InvestigationCase.transaction_record_id,
        )
        .join(
            RiskAssessment,
            RiskAssessment.transaction_record_id == TransactionRecord.id,
        )
        .outerjoin(User, User.id == InvestigationCase.assigned_to_user_id)
    )


def _load_case(db: Session, case_id: int):
    row = db.execute(_case_query().where(InvestigationCase.id == case_id)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return row


def _case_detail(
    db: Session,
    case: InvestigationCase,
    transaction: TransactionRecord,
    assessment: RiskAssessment,
    assigned_user: User | None,
) -> InvestigationCaseDetailResponse:
    notes: Sequence[CaseNote] = db.scalars(
        select(CaseNote)
        .where(CaseNote.case_id == case.id)
        .order_by(CaseNote.created_at.asc(), CaseNote.id.asc())
    ).all()
    events: Sequence[AuditEvent] = db.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.resource_type == "case",
            AuditEvent.resource_id == case.case_number,
        )
        .order_by(AuditEvent.created_at.asc(), AuditEvent.id.asc())
    ).all()
    return InvestigationCaseDetailResponse(
        case=_case_out(case, transaction, assessment, assigned_user),
        notes=[CaseNoteOut.model_validate(note) for note in notes],
        activity=[
            CaseActivityOut(
                id=event.id,
                actor_user_id=event.actor_user_id,
                action=event.action,
                details=event.details,
                created_at=event.created_at,
            )
            for event in events
        ],
    )


@router.post(
    "",
    response_model=InvestigationCaseDetailResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*ADMIN_ANALYST))],
)
def create_case(
    payload: CaseCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvestigationCaseDetailResponse:
    row = db.execute(
        select(TransactionRecord, RiskAssessment)
        .join(
            RiskAssessment,
            RiskAssessment.transaction_record_id == TransactionRecord.id,
        )
        .where(TransactionRecord.transaction_id == payload.transaction_id)
    ).first()
    if row is None:
        raise HTTPException(
            status_code=404,
            detail="A saved scored transaction is required to create a case",
        )
    transaction, assessment = row
    existing = db.scalar(
        select(InvestigationCase).where(
            InvestigationCase.transaction_record_id == transaction.id
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Transaction already has investigation case {existing.case_number}",
        )

    default_priority = {
        "high": "high",
        "medium": "medium",
        "low": "low",
    }.get(assessment.risk_band, "medium")
    case = InvestigationCase(
        case_number=f"SG-{datetime.now(UTC):%Y%m%d}-{uuid4().hex[:8].upper()}",
        transaction_record_id=transaction.id,
        title=payload.title or f"Review transaction {transaction.transaction_id}",
        description=payload.description,
        priority=payload.priority or default_priority,
        status="open",
        assigned_to_user_id=current_user.id,
        created_by_user_id=current_user.id,
    )
    db.add(case)
    try:
        db.flush()
        record_audit_event(
            db,
            actor_user_id=current_user.id,
            action="case.created",
            resource_type="case",
            resource_id=case.case_number,
            details={
                "transaction_id": transaction.transaction_id,
                "priority": case.priority,
                "assigned_to_user_id": case.assigned_to_user_id,
            },
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An investigation case already exists for this transaction",
        ) from exc
    db.refresh(case)
    assigned_user = db.get(User, case.assigned_to_user_id)
    return _case_detail(db, case, transaction, assessment, assigned_user)


@router.get(
    "/summary",
    response_model=InvestigationCaseSummaryResponse,
    dependencies=[Depends(require_roles(*ADMIN_ANALYST))],
)
def case_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvestigationCaseSummaryResponse:
    filters = []
    if current_user.role != "admin":
        filters.append(
            or_(
                InvestigationCase.assigned_to_user_id == current_user.id,
                InvestigationCase.assigned_to_user_id.is_(None),
            )
        )
    base = select(InvestigationCase)
    if filters:
        base = base.where(*filters)
    total = int(
        db.scalar(select(func.count()).select_from(base.subquery())) or 0
    )
    counts = db.execute(
        select(InvestigationCase.status, func.count(InvestigationCase.id))
        .where(*filters)
        .group_by(InvestigationCase.status)
    ).all()
    status_counts = {str(key): int(value) for key, value in counts}
    high_priority = int(
        db.scalar(
            select(func.count())
            .select_from(InvestigationCase)
            .where(*filters, InvestigationCase.priority.in_(["high", "critical"]))
        )
        or 0
    )
    unassigned = int(
        db.scalar(
            select(func.count())
            .select_from(InvestigationCase)
            .where(*filters, InvestigationCase.assigned_to_user_id.is_(None))
        )
        or 0
    )
    return InvestigationCaseSummaryResponse(
        total_cases=total,
        open_cases=status_counts.get("open", 0),
        in_progress_cases=status_counts.get("in_progress", 0),
        resolved_cases=status_counts.get("resolved", 0),
        high_priority=high_priority,
        unassigned_cases=unassigned,
    )


@router.get(
    "",
    response_model=InvestigationCaseListResponse,
    dependencies=[Depends(require_roles(*ADMIN_ANALYST))],
)
def list_cases(
    case_status: str | None = Query(default=None, alias="status"),
    priority: str | None = None,
    transaction_id: str | None = None,
    assigned_to_me: bool = False,
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvestigationCaseListResponse:
    if skip < 0:
        raise HTTPException(status_code=422, detail="skip must be zero or greater")
    limit = min(max(limit, 1), 200)
    if case_status is not None and case_status not in {"open", "in_progress", "resolved"}:
        raise HTTPException(status_code=422, detail="Invalid case status")
    if priority is not None and priority not in {"low", "medium", "high", "critical"}:
        raise HTTPException(status_code=422, detail="Invalid case priority")

    statement = _case_query()
    count_statement = (
        select(func.count(InvestigationCase.id))
        .select_from(InvestigationCase)
        .join(
            TransactionRecord,
            TransactionRecord.id == InvestigationCase.transaction_record_id,
        )
    )
    filters = []
    if current_user.role != "admin":
        filters.append(
            or_(
                InvestigationCase.assigned_to_user_id == current_user.id,
                InvestigationCase.assigned_to_user_id.is_(None),
            )
        )
    if assigned_to_me:
        filters.append(InvestigationCase.assigned_to_user_id == current_user.id)
    if case_status:
        filters.append(InvestigationCase.status == case_status)
    if priority:
        filters.append(InvestigationCase.priority == priority)
    if transaction_id:
        filters.append(TransactionRecord.transaction_id.ilike(f"%{transaction_id}%"))
    if filters:
        statement = statement.where(*filters)
        count_statement = count_statement.where(*filters)

    total = int(db.scalar(count_statement) or 0)
    rows = db.execute(
        statement.order_by(
            InvestigationCase.created_at.desc(),
            InvestigationCase.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    ).all()
    return InvestigationCaseListResponse(
        items=[
            _case_out(case, transaction, assessment, assigned_user)
            for case, transaction, assessment, assigned_user in rows
        ],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{case_id}",
    response_model=InvestigationCaseDetailResponse,
    dependencies=[Depends(require_roles(*ADMIN_ANALYST))],
)
def get_case(
    case_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvestigationCaseDetailResponse:
    case, transaction, assessment, assigned_user = _load_case(db, case_id)
    _require_case_view(case, current_user)
    return _case_detail(db, case, transaction, assessment, assigned_user)


@router.patch(
    "/{case_id}/assignment",
    response_model=InvestigationCaseOut,
    dependencies=[Depends(require_roles(*ADMIN_ANALYST))],
)
def update_case_assignment(
    case_id: int,
    payload: CaseAssignmentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvestigationCaseOut:
    case, transaction, assessment, _ = _load_case(db, case_id)
    if current_user.role == "admin":
        if payload.assigned_to_user_id is not None:
            assignee = db.get(User, payload.assigned_to_user_id)
            if (
                assignee is None
                or not assignee.is_active
                or assignee.role not in {"analyst", "admin"}
            ):
                raise HTTPException(
                    status_code=422,
                    detail="Cases can only be assigned to active analysts or administrators",
                )
        else:
            assignee = None
    else:
        if payload.assigned_to_user_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="Analysts can only claim unassigned cases for themselves",
            )
        if case.assigned_to_user_id not in (None, current_user.id):
            raise HTTPException(status_code=403, detail="Case is assigned to another analyst")
        assignee = current_user

    previous_assignee = case.assigned_to_user_id
    case.assigned_to_user_id = assignee.id if assignee else None
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="case.assignment_changed",
        resource_type="case",
        resource_id=case.case_number,
        details={
            "previous_assigned_to_user_id": previous_assignee,
            "assigned_to_user_id": case.assigned_to_user_id,
        },
    )
    db.commit()
    db.refresh(case)
    return _case_out(case, transaction, assessment, assignee)


@router.patch(
    "/{case_id}/status",
    response_model=InvestigationCaseOut,
    dependencies=[Depends(require_roles(*ADMIN_ANALYST))],
)
def update_case_status(
    case_id: int,
    payload: CaseStatusRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvestigationCaseOut:
    case, transaction, assessment, assigned_user = _load_case(db, case_id)
    if current_user.role != "admin" and case.assigned_to_user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the assigned analyst can update this case",
        )

    previous_status = case.status
    now = datetime.now(UTC)
    if payload.status == "in_progress":
        if payload.resolution_outcome is not None:
            raise HTTPException(
                status_code=422,
                detail="Outcome is only valid when resolving a case",
            )
        if case.status == "open":
            case.status = "in_progress"
        elif case.status == "resolved" and current_user.role == "admin":
            case.status = "in_progress"
            case.resolution_outcome = None
            case.resolved_at = None
            case.resolved_by_user_id = None
        else:
            raise HTTPException(status_code=409, detail="Invalid case status transition")
    elif payload.status == "resolved":
        if case.status != "in_progress":
            raise HTTPException(
                status_code=409,
                detail="Move a case to in progress before resolving it",
            )
        if payload.resolution_outcome is None:
            raise HTTPException(status_code=422, detail="A resolution outcome is required")
        case.status = "resolved"
        case.resolution_outcome = payload.resolution_outcome
        case.resolved_at = now
        case.resolved_by_user_id = current_user.id
    else:
        raise HTTPException(
            status_code=409,
            detail="Cases can only be reopened by an administrator using in_progress",
        )

    case.updated_at = now
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="case.status_changed",
        resource_type="case",
        resource_id=case.case_number,
        details={
            "previous_status": previous_status,
            "new_status": case.status,
            "resolution_outcome": case.resolution_outcome,
        },
    )
    db.commit()
    db.refresh(case)
    return _case_out(case, transaction, assessment, assigned_user)


@router.post(
    "/{case_id}/notes",
    response_model=CaseNoteOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(*ADMIN_ANALYST))],
)
def add_case_note(
    case_id: int,
    payload: CaseNoteCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CaseNoteOut:
    case, _, _, _ = _load_case(db, case_id)
    if current_user.role != "admin" and case.assigned_to_user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="Claim this case before adding investigation notes",
        )
    if case.status == "resolved":
        raise HTTPException(status_code=409, detail="Resolved cases are read-only")

    note = CaseNote(
        case_id=case.id,
        author_user_id=current_user.id,
        note_type=payload.note_type,
        content=payload.content,
    )
    db.add(note)
    record_audit_event(
        db,
        actor_user_id=current_user.id,
        action="case.note_added",
        resource_type="case",
        resource_id=case.case_number,
        details={"note_type": payload.note_type},
    )
    db.commit()
    db.refresh(note)
    return CaseNoteOut.model_validate(note)
