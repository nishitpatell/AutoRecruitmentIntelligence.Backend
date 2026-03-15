from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.domain.constants import ROLE_APPLICANT, ROLE_EMPLOYER
from app.domain.models import AuthenticatedUser
from app.infrastructure.delta_reader import DeltaTableReader
from app.infrastructure.ingest_gateway import IngestScriptGateway
from app.infrastructure.jwt_provider import JWTProvider
from app.infrastructure.sqlite_account_repository import SQLiteAccountRepository
from app.repositories.analytics_repository import DeltaAnalyticsRepository
from app.services.analytics_service import AnalyticsService
from app.services.applicant_service import ApplicantService
from app.services.auth_service import AuthContext, AuthService
from app.services.upload_service import UploadService

security = HTTPBearer(auto_error=False)


def get_app_settings() -> Settings:
    return get_settings()


@lru_cache
def _build_account_repository() -> SQLiteAccountRepository:
    settings = get_settings()
    return SQLiteAccountRepository(settings.sqlite_db_file)


def get_account_repository() -> SQLiteAccountRepository:
    return _build_account_repository()


@lru_cache
def _build_jwt_provider() -> JWTProvider:
    return JWTProvider(get_settings())


@lru_cache
def _build_auth_service() -> AuthService:
    return AuthService(
        account_repository=_build_account_repository(),
        jwt_provider=_build_jwt_provider(),
    )


def get_auth_service() -> AuthService:
    return _build_auth_service()


def get_current_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    auth_service: AuthService = Depends(get_auth_service),
) -> AuthContext:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token.",
        )

    try:
        return auth_service.get_context_from_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc


def get_current_user(context: AuthContext = Depends(get_current_auth_context)) -> AuthenticatedUser:
    return context.user


def get_current_user_job_ids(context: AuthContext = Depends(get_current_auth_context)) -> list[str]:
    return context.job_ids


def require_employer_user(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    if user.role != ROLE_EMPLOYER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only employer accounts can access this endpoint.",
        )
    return user


def require_applicant_user(
    user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    if user.role != ROLE_APPLICANT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only applicant accounts can access this endpoint.",
        )
    return user


@lru_cache
def _build_analytics_service() -> AnalyticsService:
    settings = get_settings()
    table_reader = DeltaTableReader(settings)
    repository = DeltaAnalyticsRepository(table_reader)
    return AnalyticsService(repository=repository, settings=settings)


def get_analytics_service() -> AnalyticsService:
    return _build_analytics_service()


@lru_cache
def _build_applicant_service() -> ApplicantService:
    settings = get_settings()
    table_reader = DeltaTableReader(settings)
    repository = DeltaAnalyticsRepository(table_reader)
    return ApplicantService(
        account_repository=_build_account_repository(),
        analytics_repository=repository,
    )


def get_applicant_service() -> ApplicantService:
    return _build_applicant_service()


@lru_cache
def _build_upload_service() -> UploadService:
    settings = get_settings()
    gateway = IngestScriptGateway(settings)
    return UploadService(
        settings=settings,
        queue_gateway=gateway,
        account_repository=_build_account_repository(),
    )


def get_upload_service() -> UploadService:
    return _build_upload_service()
