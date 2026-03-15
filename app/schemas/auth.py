from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    role: Literal["employer", "applicant"]
    job_ids: list[str] = Field(default_factory=list)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class AuthUserResponse(BaseModel):
    user_id: str
    email: EmailStr
    full_name: str
    role: Literal["employer", "applicant"]
    is_active: bool
    job_ids: list[str]


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: AuthUserResponse


class JobAccessUpsertRequest(BaseModel):
    user_id: str
    job_ids: list[str] = Field(default_factory=list)


class JobAccessUpdateRequest(BaseModel):
    job_ids: list[str] = Field(default_factory=list)


class JobAccessResponse(BaseModel):
    user_id: str
    job_ids: list[str]
