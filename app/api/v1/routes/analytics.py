from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import (
    get_analytics_service,
    get_current_user_job_ids,
    require_employer_user,
)
from app.schemas.analytics import (
    CandidatesInProgressResponse,
    CostPerHireResponse,
    DiversityMetricsResponse,
    FunnelConversionResponse,
    InterviewToOfferResponse,
    OfferAcceptanceRateResponse,
    QualityMetricsResponse,
    QualityOfHireResponse,
    ScreeningYieldResponse,
    SkillGapsResponse,
    SourceEfficiencyResponse,
    TimeToHireResponse,
)
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _to_job_scope(job_ids: list[str]) -> set[str]:
    return {job_id for job_id in job_ids if job_id}


@router.get("/dashboard/screening-yield", response_model=ScreeningYieldResponse)
def screening_yield(
    job_id: str | None = Query(default=None),
    threshold: float | None = Query(default=None, ge=0, le=100),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> ScreeningYieldResponse:
    return analytics_service.screening_yield(
        job_id=job_id,
        threshold=threshold,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/dashboard/skill-gaps", response_model=SkillGapsResponse)
def skill_gaps(
    job_id: str | None = Query(default=None),
    required_skills: list[str] | None = Query(default=None),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> SkillGapsResponse:
    return analytics_service.skill_gaps(
        job_id=job_id,
        required_skills=required_skills,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/dashboard/quality-metrics", response_model=QualityMetricsResponse)
def quality_metrics(
    job_id: str | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=90),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> QualityMetricsResponse:
    return analytics_service.quality_metrics(
        job_id=job_id,
        days=days,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/recruiter/time-to-hire", response_model=TimeToHireResponse)
def recruiter_time_to_hire(
    job_id: str | None = Query(default=None),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> TimeToHireResponse:
    return analytics_service.recruiter_time_to_hire(
        job_id=job_id,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/recruiter/source-efficiency", response_model=SourceEfficiencyResponse)
def recruiter_source_efficiency(
    job_id: str | None = Query(default=None),
    threshold: float | None = Query(default=None, ge=0, le=100),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> SourceEfficiencyResponse:
    return analytics_service.recruiter_source_efficiency(
        job_id=job_id,
        threshold=threshold,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/recruiter/funnel-conversion", response_model=FunnelConversionResponse)
def recruiter_funnel_conversion(
    job_id: str | None = Query(default=None),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> FunnelConversionResponse:
    return analytics_service.recruiter_funnel_conversion(
        job_id=job_id,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/manager/candidates-in-progress", response_model=CandidatesInProgressResponse)
def manager_candidates_in_progress(
    job_id: str | None = Query(default=None),
    min_score: float = Query(default=75, ge=0, le=100),
    limit: int = Query(default=10, ge=1, le=50),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> CandidatesInProgressResponse:
    return analytics_service.manager_candidates_in_progress(
        job_id=job_id,
        min_score=min_score,
        limit=limit,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/manager/quality-of-hire", response_model=QualityOfHireResponse)
def manager_quality_of_hire(
    job_id: str | None = Query(default=None),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> QualityOfHireResponse:
    return analytics_service.manager_quality_of_hire(
        job_id=job_id,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/manager/interview-to-offer", response_model=InterviewToOfferResponse)
def manager_interview_to_offer(
    job_id: str | None = Query(default=None),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> InterviewToOfferResponse:
    return analytics_service.manager_interview_to_offer(
        job_id=job_id,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/executive/cost-per-hire", response_model=CostPerHireResponse)
def executive_cost_per_hire(
    job_id: str | None = Query(default=None),
    sourcing_cost_per_candidate: float = Query(default=120.0, ge=0),
    interview_cost_per_candidate: float = Query(default=200.0, ge=0),
    offer_processing_cost: float = Query(default=350.0, ge=0),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> CostPerHireResponse:
    return analytics_service.executive_cost_per_hire(
        job_id=job_id,
        sourcing_cost_per_candidate=sourcing_cost_per_candidate,
        interview_cost_per_candidate=interview_cost_per_candidate,
        offer_processing_cost=offer_processing_cost,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/executive/offer-acceptance-rate", response_model=OfferAcceptanceRateResponse)
def executive_offer_acceptance_rate(
    job_id: str | None = Query(default=None),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> OfferAcceptanceRateResponse:
    return analytics_service.executive_offer_acceptance_rate(
        job_id=job_id,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )


@router.get("/executive/diversity-metrics", response_model=DiversityMetricsResponse)
def executive_diversity_metrics(
    job_id: str | None = Query(default=None),
    user=Depends(require_employer_user),
    user_job_ids: list[str] = Depends(get_current_user_job_ids),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> DiversityMetricsResponse:
    return analytics_service.executive_diversity_metrics(
        job_id=job_id,
        allowed_job_ids=_to_job_scope(user_job_ids),
    )
