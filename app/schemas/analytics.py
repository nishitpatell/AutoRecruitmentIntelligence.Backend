from __future__ import annotations

from pydantic import BaseModel, Field


class ScreeningYieldResponse(BaseModel):
    job_id: str | None = None
    total_screened: int
    shortlisted: int
    screening_yield_pct: float
    threshold: float


class SkillGapItem(BaseModel):
    skill: str
    missing_count: int


class SkillGapsResponse(BaseModel):
    job_id: str | None = None
    required_skills: list[str]
    gaps: list[SkillGapItem]


class QualityMetricPoint(BaseModel):
    date: str
    average_resume_score: float
    sample_size: int


class QualityMetricsResponse(BaseModel):
    job_id: str | None = None
    days: int
    points: list[QualityMetricPoint]


class TimeToHireResponse(BaseModel):
    job_id: str | None = None
    applications: int
    offers: int
    hires: int
    average_days_to_hire: float
    median_days_to_hire: float
    p90_days_to_hire: float


class SourceEfficiencyItem(BaseModel):
    source: str
    total_candidates: int
    shortlisted_candidates: int
    efficiency_pct: float


class SourceEfficiencyResponse(BaseModel):
    job_id: str | None = None
    threshold: float
    sources: list[SourceEfficiencyItem]


class FunnelStage(BaseModel):
    stage: str
    count: int
    conversion_from_previous_pct: float = Field(default=0.0)


class FunnelConversionResponse(BaseModel):
    job_id: str | None = None
    stages: list[FunnelStage]


class CandidateInProgress(BaseModel):
    candidate_name: str
    current_role: str | None = None
    job_id: str
    final_match_score: float
    years_experience: float
    stage: str
    s3_document_path: str | None = None


class CandidatesInProgressResponse(BaseModel):
    job_id: str | None = None
    min_score: float
    candidates: list[CandidateInProgress]


class QualityOfHireResponse(BaseModel):
    job_id: str | None = None
    sample_size: int
    quality_of_hire_score: float
    skill_alignment_score: float
    semantic_fit_score: float


class InterviewToOfferResponse(BaseModel):
    job_id: str | None = None
    interviews: int
    offers: int
    interview_to_offer_ratio_pct: float


class CostBreakdown(BaseModel):
    sourcing_cost_total: float
    interview_cost_total: float
    offer_processing_cost_total: float


class CostPerHireResponse(BaseModel):
    job_id: str | None = None
    hires: int
    total_cost: float
    cost_per_hire: float
    breakdown: CostBreakdown


class OfferAcceptanceRateResponse(BaseModel):
    job_id: str | None = None
    offers: int
    accepted: int
    offer_acceptance_rate_pct: float


class DiversityBucket(BaseModel):
    group: str
    count: int
    percentage: float


class DiversityMetricsResponse(BaseModel):
    job_id: str | None = None
    data_available: bool
    note: str
    gender_distribution: list[DiversityBucket]
    ethnicity_distribution: list[DiversityBucket]
    disability_distribution: list[DiversityBucket]
