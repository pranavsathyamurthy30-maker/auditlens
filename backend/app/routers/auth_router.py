"""Authentication endpoints: register, login, and current user profile."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.audit import log_action
from app.auth import (
    create_access_token,
    get_client_ip,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models import User
from app.schemas import (
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, request: Request, db: Session = Depends(get_db)):
    """Register a new account (assigned the least-privileged 'viewer' role)."""
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="viewer",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    log_action(
        db=db,
        user=user,
        action="LOGIN",
        ip_address=get_client_ip(request),
        status="SUCCESS",
        details="New viewer account registered and authenticated",
    )

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, request: Request, db: Session = Depends(get_db)):
    """Verify email/password and return a signed JWT access token."""
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    ip = get_client_ip(request)

    if not user or not verify_password(payload.password, user.password_hash):
        log_action(
            db=db,
            user=user,
            user_email=payload.email.lower(),
            role=user.role if user else "anonymous",
            action="LOGIN",
            ip_address=ip,
            status="FAILED",
            details="Invalid email or password attempt",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    log_action(
        db=db,
        user=user,
        action="LOGIN",
        ip_address=ip,
        status="SUCCESS",
        details="User logged in successfully",
    )

    token = create_access_token(user)
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile and RBAC role."""
    return current_user
