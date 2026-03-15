from __future__ import annotations

from typing import Protocol

import pandas as pd

from app.domain.models import ApplicationRecord, AuthenticatedUser, UploadEventRecord


class CandidateAnalyticsRepository(Protocol):
    def get_bronze(self, job_id: str | None = None) -> pd.DataFrame:
        ...

    def get_silver(self, job_id: str | None = None) -> pd.DataFrame:
        ...

    def get_gold(self, job_id: str | None = None) -> pd.DataFrame:
        ...


class ResumeQueueGateway(Protocol):
    def queue_resume(
        self,
        file_path: str,
        candidate_name: str,
        job_id: str,
        metadata: dict[str, str] | None = None,
    ) -> None:
        ...


class AccountRepository(Protocol):
    def create_user(
        self,
        email: str,
        full_name: str,
        role: str,
        password_hash: str,
    ) -> AuthenticatedUser:
        ...

    def get_user_by_email(self, email: str) -> AuthenticatedUser | None:
        ...

    def get_user_by_id(self, user_id: str) -> AuthenticatedUser | None:
        ...

    def get_password_hash(self, user_id: str) -> str | None:
        ...

    def set_job_access(self, user_id: str, job_ids: list[str]) -> None:
        ...

    def add_job_access(self, user_id: str, job_id: str) -> None:
        ...

    def list_job_access(self, user_id: str) -> list[str]:
        ...

    def create_application(
        self,
        applicant_user_id: str,
        uploader_user_id: str,
        job_id: str,
        candidate_name: str,
    ) -> ApplicationRecord:
        ...

    def get_application(self, application_id: str) -> ApplicationRecord | None:
        ...

    def list_applications_for_applicant(self, applicant_user_id: str) -> list[ApplicationRecord]:
        ...

    def record_upload_event(
        self,
        application_id: str,
        uploader_user_id: str,
        applicant_user_id: str,
        job_id: str,
        candidate_name: str,
        local_file_path: str,
        stored_file_name: str,
    ) -> UploadEventRecord:
        ...

    def list_upload_events_for_applicant(self, applicant_user_id: str) -> list[UploadEventRecord]:
        ...
