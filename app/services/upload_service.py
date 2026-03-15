from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile

from app.core.config import Settings
from app.domain.constants import ROLE_APPLICANT, ROLE_EMPLOYER
from app.domain.contracts import AccountRepository, ResumeQueueGateway
from app.domain.models import AuthenticatedUser
from app.schemas.upload import ResumeUploadResponse


def _sanitize_token(value: str) -> str:
    sanitized = re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_").lower()
    return sanitized or "candidate"


class UploadService:
    def __init__(
        self,
        settings: Settings,
        queue_gateway: ResumeQueueGateway,
        account_repository: AccountRepository,
    ) -> None:
        self._settings = settings
        self._queue_gateway = queue_gateway
        self._account_repository = account_repository

    def _resolve_applicant_user_id(
        self,
        uploader_user: AuthenticatedUser,
        applicant_user_id: str | None,
    ) -> str:
        if uploader_user.role == ROLE_APPLICANT:
            return uploader_user.user_id

        if uploader_user.role != ROLE_EMPLOYER:
            raise ValueError("Only employer and applicant roles are supported for uploads.")

        if not applicant_user_id:
            raise ValueError("applicant_user_id is required when an employer uploads a resume.")

        applicant_user = self._account_repository.get_user_by_id(applicant_user_id)
        if applicant_user is None or not applicant_user.is_active:
            raise ValueError("applicant_user_id does not belong to an active account.")
        if applicant_user.role != ROLE_APPLICANT:
            raise ValueError("applicant_user_id must belong to an applicant account.")

        return applicant_user.user_id

    def save_and_queue(
        self,
        upload_file: UploadFile,
        candidate_name: str,
        job_id: str,
        uploader_user: AuthenticatedUser,
        applicant_user_id: str | None = None,
    ) -> ResumeUploadResponse:
        filename = upload_file.filename or ""
        if not filename.lower().endswith(".pdf"):
            raise ValueError("Only PDF files are supported.")

        payload = upload_file.file.read()
        if not payload:
            raise ValueError("Uploaded PDF is empty.")

        cleaned_candidate_name = candidate_name.strip()
        if not cleaned_candidate_name:
            raise ValueError("candidate_name cannot be empty.")

        cleaned_job_id = job_id.strip()
        if not cleaned_job_id:
            raise ValueError("job_id cannot be empty.")

        resolved_applicant_user_id = self._resolve_applicant_user_id(
            uploader_user=uploader_user,
            applicant_user_id=applicant_user_id,
        )

        application = self._account_repository.create_application(
            applicant_user_id=resolved_applicant_user_id,
            uploader_user_id=uploader_user.user_id,
            job_id=cleaned_job_id,
            candidate_name=cleaned_candidate_name,
        )

        candidate_token = _sanitize_token(cleaned_candidate_name)
        job_token = _sanitize_token(cleaned_job_id)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")

        target_name = f"{job_token}_{candidate_token}_{application.application_id}_{timestamp}.pdf"
        target_dir = self._settings.upload_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        target_path = Path(target_dir) / target_name
        with target_path.open("wb") as output_file:
            output_file.write(payload)

        upload_timestamp = datetime.now(timezone.utc).isoformat()
        ownership_metadata = {
            "application_id": application.application_id,
            "uploader_user_id": uploader_user.user_id,
            "applicant_user_id": resolved_applicant_user_id,
            "uploader_role": uploader_user.role,
            "upload_timestamp": upload_timestamp,
        }

        self._queue_gateway.queue_resume(
            file_path=str(target_path),
            candidate_name=cleaned_candidate_name,
            job_id=cleaned_job_id,
            metadata=ownership_metadata,
        )

        self._account_repository.record_upload_event(
            application_id=application.application_id,
            uploader_user_id=uploader_user.user_id,
            applicant_user_id=resolved_applicant_user_id,
            job_id=cleaned_job_id,
            candidate_name=cleaned_candidate_name,
            local_file_path=str(target_path),
            stored_file_name=target_name,
        )

        return ResumeUploadResponse(
            message="Resume uploaded and queued for ingestion.",
            application_id=application.application_id,
            stored_file_path=str(target_path),
            stored_file_name=target_name,
            candidate_name=cleaned_candidate_name,
            job_id=cleaned_job_id,
            uploader_user_id=uploader_user.user_id,
            applicant_user_id=resolved_applicant_user_id,
            queued_to_pipeline=True,
        )
