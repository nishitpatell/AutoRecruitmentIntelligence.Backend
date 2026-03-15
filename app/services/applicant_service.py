from __future__ import annotations

from app.domain.constants import LEGACY_OWNER
from app.domain.contracts import AccountRepository, CandidateAnalyticsRepository
from app.schemas.applicant import (
    ApplicantApplicationItem,
    ApplicantApplicationsResponse,
    ApplicantResumeItem,
    ApplicantResumesResponse,
)


class ApplicantService:
    def __init__(
        self,
        account_repository: AccountRepository,
        analytics_repository: CandidateAnalyticsRepository,
    ) -> None:
        self._account_repository = account_repository
        self._analytics_repository = analytics_repository

    def get_my_applications(self, applicant_user_id: str) -> ApplicantApplicationsResponse:
        applications = self._account_repository.list_applications_for_applicant(applicant_user_id)
        bronze_df = self._analytics_repository.get_bronze(job_id=None)
        silver_df = self._analytics_repository.get_silver(job_id=None)
        gold_df = self._analytics_repository.get_gold(job_id=None)

        bronze_status = {}
        bronze_path = {}
        if not bronze_df.empty and "application_id" in bronze_df.columns:
            for row in bronze_df.itertuples(index=False):
                application_id = str(getattr(row, "application_id", ""))
                if application_id:
                    bronze_status[application_id] = str(getattr(row, "status", "pending_silver"))
                    bronze_path[application_id] = getattr(row, "s3_document_path", None)

        silver_ids = set()
        if not silver_df.empty and "application_id" in silver_df.columns:
            silver_ids = {str(value) for value in silver_df["application_id"].dropna().tolist()}

        gold_ids = set()
        if not gold_df.empty and "application_id" in gold_df.columns:
            gold_ids = {str(value) for value in gold_df["application_id"].dropna().tolist()}

        items: list[ApplicantApplicationItem] = []
        for app in applications:
            if app.application_id in gold_ids:
                status = "scored"
            elif app.application_id in silver_ids:
                status = "parsed"
            else:
                status = bronze_status.get(app.application_id, "uploaded")

            items.append(
                ApplicantApplicationItem(
                    application_id=app.application_id,
                    job_id=app.job_id,
                    candidate_name=app.candidate_name,
                    created_at=app.created_at,
                    status=status,
                    s3_document_path=bronze_path.get(app.application_id),
                )
            )

        return ApplicantApplicationsResponse(
            applicant_user_id=applicant_user_id,
            applications=items,
        )

    def get_my_resumes(self, applicant_user_id: str) -> ApplicantResumesResponse:
        upload_events = self._account_repository.list_upload_events_for_applicant(applicant_user_id)
        bronze_df = self._analytics_repository.get_bronze(job_id=None)

        bronze_path_by_application: dict[str, str | None] = {}
        if not bronze_df.empty and "application_id" in bronze_df.columns:
            for row in bronze_df.itertuples(index=False):
                application_id = str(getattr(row, "application_id", ""))
                owner = str(getattr(row, "applicant_user_id", LEGACY_OWNER))
                if application_id and owner == applicant_user_id:
                    bronze_path_by_application[application_id] = getattr(row, "s3_document_path", None)

        resumes = [
            ApplicantResumeItem(
                application_id=event.application_id,
                job_id=event.job_id,
                candidate_name=event.candidate_name,
                upload_timestamp=event.upload_timestamp,
                stored_file_name=event.stored_file_name,
                local_file_path=event.local_file_path,
                s3_document_path=bronze_path_by_application.get(event.application_id),
            )
            for event in upload_events
        ]

        return ApplicantResumesResponse(applicant_user_id=applicant_user_id, resumes=resumes)
