from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: str
    email: str
    full_name: str
    role: str
    is_active: bool


@dataclass(frozen=True)
class ApplicationRecord:
    application_id: str
    applicant_user_id: str
    uploader_user_id: str
    job_id: str
    candidate_name: str
    created_at: str


@dataclass(frozen=True)
class UploadEventRecord:
    event_id: str
    application_id: str
    uploader_user_id: str
    applicant_user_id: str
    job_id: str
    candidate_name: str
    local_file_path: str
    stored_file_name: str
    upload_timestamp: str
