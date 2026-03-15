from __future__ import annotations

from pydantic import BaseModel


class ResumeUploadResponse(BaseModel):
    message: str
    application_id: str
    stored_file_path: str
    stored_file_name: str
    candidate_name: str
    job_id: str
    uploader_user_id: str
    applicant_user_id: str
    queued_to_pipeline: bool
