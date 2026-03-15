from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.dependencies import get_applicant_service, require_applicant_user
from app.schemas.applicant import ApplicantApplicationsResponse, ApplicantResumesResponse
from app.services.applicant_service import ApplicantService

router = APIRouter(prefix="/applicant", tags=["applicant"])


@router.get("/my-applications", response_model=ApplicantApplicationsResponse)
def my_applications(
    user=Depends(require_applicant_user),
    applicant_service: ApplicantService = Depends(get_applicant_service),
) -> ApplicantApplicationsResponse:
    return applicant_service.get_my_applications(applicant_user_id=user.user_id)


@router.get("/my-resumes", response_model=ApplicantResumesResponse)
def my_resumes(
    user=Depends(require_applicant_user),
    applicant_service: ApplicantService = Depends(get_applicant_service),
) -> ApplicantResumesResponse:
    return applicant_service.get_my_resumes(applicant_user_id=user.user_id)
