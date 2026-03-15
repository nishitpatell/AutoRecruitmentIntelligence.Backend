from __future__ import annotations

from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from app.core.config import Settings
from app.domain.models import AuthenticatedUser


class JWTProvider:
    def __init__(self, settings: Settings) -> None:
        self._secret_key = settings.jwt_secret_key
        self._algorithm = settings.jwt_algorithm
        self._expire_minutes = settings.jwt_expire_minutes

    def create_access_token(self, user: AuthenticatedUser) -> str:
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=self._expire_minutes)
        payload = {
            "sub": user.user_id,
            "email": user.email,
            "role": user.role,
            "exp": expires_at,
        }
        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    @property
    def expire_minutes(self) -> int:
        return self._expire_minutes

    def decode_access_token(self, token: str) -> dict[str, str]:
        try:
            payload = jwt.decode(token, self._secret_key, algorithms=[self._algorithm])
        except JWTError as exc:
            raise ValueError("Invalid or expired access token.") from exc

        user_id = payload.get("sub")
        if not user_id:
            raise ValueError("Token payload missing subject.")

        return {
            "sub": str(user_id),
            "email": str(payload.get("email", "")),
            "role": str(payload.get("role", "")),
        }
