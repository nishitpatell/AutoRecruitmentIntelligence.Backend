from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import (
    get_auth_service,
    get_current_auth_context,
    require_employer_user,
)
from app.schemas.auth import (
    AuthResponse,
    AuthUserResponse,
    JobAccessResponse,
    JobAccessUpdateRequest,
    LoginRequest,
    RegisterRequest,
)
from app.services.auth_service import AuthContext, AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(
    request: RegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    try:
        return auth_service.register_user(
            email=str(request.email),
            password=request.password,
            full_name=request.full_name,
            role=request.role,
            job_ids=request.job_ids,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/login", response_model=AuthResponse)
def login(
    request: LoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthResponse:
    try:
        return auth_service.login_user(email=str(request.email), password=request.password)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.get("/me", response_model=AuthUserResponse)
def get_me(context: AuthContext = Depends(get_current_auth_context)) -> AuthUserResponse:
    return AuthUserResponse(
        user_id=context.user.user_id,
        email=context.user.email,
        full_name=context.user.full_name,
        role=context.user.role,
        is_active=context.user.is_active,
        job_ids=context.job_ids,
    )


@router.put("/me/job-access", response_model=JobAccessResponse)
def update_my_job_access(
    request: JobAccessUpdateRequest,
    user=Depends(require_employer_user),
    auth_service: AuthService = Depends(get_auth_service),
) -> JobAccessResponse:
    try:
        updated_job_ids = auth_service.assign_job_access(
            user_id=user.user_id,
            job_ids=request.job_ids,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return JobAccessResponse(user_id=user.user_id, job_ids=updated_job_ids)
