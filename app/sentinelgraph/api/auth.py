from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from sentinelgraph.api.auth_dependencies import get_current_user, require_roles
from sentinelgraph.api.schemas import (
    ActiveUpdateRequest,
    AuthTokenResponse,
    RegisterRequest,
    RoleUpdateRequest,
    UserPublic,
)
from sentinelgraph.core.audit import record_audit_event
from sentinelgraph.core.database import get_db
from sentinelgraph.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    get_jwt_secret,
    hash_password,
    verify_password,
)
from sentinelgraph.models.user import User

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])


def _public_user(user: User) -> UserPublic:
    return UserPublic.model_validate(user)


@router.post("/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserPublic:
    """Create a viewer account. Public registration never accepts a role."""
    try:
        get_jwt_secret(request.app.state.settings)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    email = str(payload.email).strip().lower()
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="viewer",
        is_active=True,
    )
    db.add(user)
    try:
        db.flush()
        record_audit_event(
            db,
            actor_user_id=user.id,
            action="user.registered",
            resource_type="user",
            resource_id=user.id,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from exc
    db.refresh(user)
    return _public_user(user)


@router.post("/login", response_model=AuthTokenResponse)
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    """Exchange email/password credentials for a short-lived JWT access token."""
    try:
        get_jwt_secret(request.app.state.settings)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    email = form.username.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    stored_hash = user.password_hash if user else DUMMY_PASSWORD_HASH
    password_valid = verify_password(form.password, stored_hash)
    if user is None or not password_valid or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user.last_login_at = datetime.now(UTC)
    record_audit_event(
        db,
        actor_user_id=user.id,
        action="auth.login_succeeded",
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
    token, expires_in = create_access_token(user.id, request.app.state.settings)
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",  # nosec B106 - OAuth2 protocol metadata, not a password.
        expires_in=expires_in,
        user=_public_user(user),
    )


@router.get("/me", response_model=UserPublic)
def get_me(user: User = Depends(get_current_user)) -> UserPublic:
    return _public_user(user)


@router.get(
    "/users",
    response_model=list[UserPublic],
    dependencies=[Depends(require_roles("admin"))],
)
def list_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[UserPublic]:
    if skip < 0:
        raise HTTPException(status_code=422, detail="skip must be zero or greater")
    limit = min(max(limit, 1), 200)
    users = db.scalars(select(User).order_by(User.created_at.desc()).offset(skip).limit(limit))
    return [_public_user(user) for user in users]


@router.patch("/users/{user_id}/role", response_model=UserPublic)
def update_user_role(
    user_id: int,
    payload: RoleUpdateRequest,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserPublic:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_admin.id and payload.role != "admin":
        raise HTTPException(
            status_code=409,
            detail="Administrators cannot demote their own account",
        )

    if user.role == "admin" and payload.role != "admin" and user.is_active:
        active_admins = db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "admin", User.is_active.is_(True))
        ) or 0
        if active_admins <= 1:
            raise HTTPException(
                status_code=409,
                detail="Cannot demote the last active administrator",
            )

    previous_role = user.role
    user.role = payload.role
    record_audit_event(
        db,
        actor_user_id=current_admin.id,
        action="user.role_changed",
        resource_type="user",
        resource_id=user.id,
        details={"previous_role": previous_role, "new_role": payload.role},
    )
    db.commit()
    db.refresh(user)
    return _public_user(user)


@router.patch("/users/{user_id}/active", response_model=UserPublic)
def update_user_active(
    user_id: int,
    payload: ActiveUpdateRequest,
    current_admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserPublic:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_admin.id and not payload.is_active:
        raise HTTPException(
            status_code=409,
            detail="Administrators cannot deactivate their own account",
        )

    if user.role == "admin" and user.is_active and not payload.is_active:
        active_admins = db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == "admin", User.is_active.is_(True))
        ) or 0
        if active_admins <= 1:
            raise HTTPException(
                status_code=409,
                detail="Cannot deactivate the last active administrator",
            )

    previous_active = user.is_active
    user.is_active = payload.is_active
    record_audit_event(
        db,
        actor_user_id=current_admin.id,
        action="user.activation_changed",
        resource_type="user",
        resource_id=user.id,
        details={"previous_is_active": previous_active, "new_is_active": payload.is_active},
    )
    db.commit()
    db.refresh(user)
    return _public_user(user)
