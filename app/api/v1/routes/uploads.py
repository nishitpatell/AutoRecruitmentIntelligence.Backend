from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.api.dependencies import get_auth_service, get_current_auth_context, get_upload_service
from app.schemas.upload import ResumeUploadResponse
from app.services.auth_service import AuthContext, AuthService
from app.services.upload_service import UploadService

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("/upload", response_model=ResumeUploadResponse, status_code=status.HTTP_201_CREATED)
def upload_resume(
    candidate_name: str = Form(...),
    job_id: str = Form(...),
    applicant_user_id: str | None = Form(default=None),
    file: UploadFile = File(...),
    auth_context: AuthContext = Depends(get_current_auth_context),
    auth_service: AuthService = Depends(get_auth_service),
    upload_service: UploadService = Depends(get_upload_service),
) -> ResumeUploadResponse:
    try:
        auth_service.ensure_employer_job_access(
            user=auth_context.user,
            job_ids=auth_context.job_ids,
            job_id=job_id,
        )

        return upload_service.save_and_queue(
            upload_file=file,
            candidate_name=candidate_name,
            job_id=job_id,
            uploader_user=auth_context.user,
            applicant_user_id=applicant_user_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (AttributeError, FileNotFoundError, ImportError) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unexpected failure while uploading resume.",
        ) from exc
