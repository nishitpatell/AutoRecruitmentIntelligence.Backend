from __future__ import annotations

from pydantic import BaseModel


class ApplicantApplicationItem(BaseModel):
    application_id: str
    job_id: str
    candidate_name: str
    created_at: str
    status: str
    s3_document_path: str | None = None


class ApplicantResumeItem(BaseModel):
    application_id: str
    job_id: str
    candidate_name: str
    upload_timestamp: str
    stored_file_name: str
    local_file_path: str
    s3_document_path: str | None = None


class ApplicantApplicationsResponse(BaseModel):
    applicant_user_id: str
    applications: list[ApplicantApplicationItem]


class ApplicantResumesResponse(BaseModel):
    applicant_user_id: str
    resumes: list[ApplicantResumeItem]
