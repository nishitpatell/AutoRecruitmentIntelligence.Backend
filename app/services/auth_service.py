from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass

from app.domain.constants import ROLE_EMPLOYER, SUPPORTED_ROLES
from app.domain.contracts import AccountRepository
from app.domain.models import AuthenticatedUser
from app.infrastructure.jwt_provider import JWTProvider
from app.schemas.auth import AuthResponse, AuthUserResponse

PBKDF2_ITERATIONS = 200_000


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    digest_b64 = base64.b64encode(digest).decode("ascii")
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt_b64}${digest_b64}"


def _verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, iterations_str, salt_b64, digest_b64 = encoded_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False

        iterations = int(iterations_str)
        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected_digest = base64.b64decode(digest_b64.encode("ascii"))
    except Exception:
        return False

    candidate_digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(candidate_digest, expected_digest)


@dataclass(frozen=True)
class AuthContext:
    user: AuthenticatedUser
    job_ids: list[str]


class AuthService:
    def __init__(self, account_repository: AccountRepository, jwt_provider: JWTProvider) -> None:
        self._account_repository = account_repository
        self._jwt_provider = jwt_provider

    @staticmethod
    def _clean_job_ids(job_ids: list[str]) -> list[str]:
        return sorted({job_id.strip() for job_id in job_ids if job_id.strip()})

    def register_user(
        self,
        email: str,
        password: str,
        full_name: str,
        role: str,
        job_ids: list[str] | None = None,
    ) -> AuthResponse:
        normalized_role = role.strip().lower()
        if normalized_role not in SUPPORTED_ROLES:
            raise ValueError(f"Unsupported role: {role}")

        existing_user = self._account_repository.get_user_by_email(email)
        if existing_user is not None:
            raise ValueError("An account with this email already exists.")

        if len(password.strip()) < 8:
            raise ValueError("Password must be at least 8 characters.")

        password_hash = _hash_password(password)
        created_user = self._account_repository.create_user(
            email=email,
            full_name=full_name.strip(),
            role=normalized_role,
            password_hash=password_hash,
        )

        cleaned_job_ids = self._clean_job_ids(job_ids or [])
        if normalized_role == ROLE_EMPLOYER and cleaned_job_ids:
            self._account_repository.set_job_access(created_user.user_id, cleaned_job_ids)

        return self.login_user(email=email, password=password)

    def login_user(self, email: str, password: str) -> AuthResponse:
        user = self._account_repository.get_user_by_email(email)
        if user is None or not user.is_active:
            raise ValueError("Invalid credentials.")

        password_hash = self._account_repository.get_password_hash(user.user_id)
        if not password_hash or not _verify_password(password, password_hash):
            raise ValueError("Invalid credentials.")

        return self._build_auth_response(user)

    def get_context_from_token(self, token: str) -> AuthContext:
        payload = self._jwt_provider.decode_access_token(token)
        user_id = payload["sub"]

        user = self._account_repository.get_user_by_id(user_id)
        if user is None or not user.is_active:
            raise ValueError("User associated with token does not exist or is inactive.")

        job_ids = self._account_repository.list_job_access(user.user_id)
        return AuthContext(user=user, job_ids=job_ids)

    def ensure_employer_job_access(self, user: AuthenticatedUser, job_ids: list[str], job_id: str) -> None:
        if user.role != ROLE_EMPLOYER:
            return

        if job_id not in set(job_ids):
            raise PermissionError("Employer does not have access to this job_id.")

    def assign_job_access(self, user_id: str, job_ids: list[str]) -> list[str]:
        user = self._account_repository.get_user_by_id(user_id)
        if user is None:
            raise ValueError("User not found.")
        if user.role != ROLE_EMPLOYER:
            raise ValueError("Job assignments are supported only for employer accounts.")

        cleaned_job_ids = self._clean_job_ids(job_ids)
        self._account_repository.set_job_access(user_id, cleaned_job_ids)
        return self._account_repository.list_job_access(user_id)

    def _build_auth_response(self, user: AuthenticatedUser) -> AuthResponse:
        token = self._jwt_provider.create_access_token(user)
        job_ids = self._account_repository.list_job_access(user.user_id)

        return AuthResponse(
            access_token=token,
            expires_in_seconds=self._jwt_provider.expire_minutes * 60,
            user=AuthUserResponse(
                user_id=user.user_id,
                email=user.email,
                full_name=user.full_name,
                role=user.role,
                is_active=user.is_active,
                job_ids=job_ids,
            ),
        )
