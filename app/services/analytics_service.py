from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256

import pandas as pd

from app.core.config import Settings
from app.domain.constants import ACTIVE_JOB_CRITERIA, SOURCE_CHANNELS
from app.domain.contracts import CandidateAnalyticsRepository
from app.schemas.analytics import (
    CandidateInProgress,
    CandidatesInProgressResponse,
    CostBreakdown,
    CostPerHireResponse,
    DiversityBucket,
    DiversityMetricsResponse,
    FunnelConversionResponse,
    FunnelStage,
    InterviewToOfferResponse,
    OfferAcceptanceRateResponse,
    QualityMetricPoint,
    QualityMetricsResponse,
    QualityOfHireResponse,
    ScreeningYieldResponse,
    SkillGapItem,
    SkillGapsResponse,
    SourceEfficiencyItem,
    SourceEfficiencyResponse,
    TimeToHireResponse,
)


def _stable_mod(identifier: str, modulo: int) -> int:
    if modulo <= 0:
        return 0
    hashed = sha256(identifier.encode("utf-8")).hexdigest()
    return int(hashed, 16) % modulo


def _to_datetime(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, utc=True, errors="coerce")


def _normalize_skills(raw_skills: object) -> set[str]:
    if isinstance(raw_skills, list):
        return {str(skill).strip().lower() for skill in raw_skills if str(skill).strip()}
    if isinstance(raw_skills, str):
        return {skill.strip().lower() for skill in raw_skills.split(",") if skill.strip()}
    return set()


class AnalyticsService:
    def __init__(self, repository: CandidateAnalyticsRepository, settings: Settings) -> None:
        self._repository = repository
        self._settings = settings

    @staticmethod
    def _score_series(df: pd.DataFrame, column: str = "final_match_score") -> pd.Series:
        if df.empty or column not in df.columns:
            return pd.Series(dtype="float64")
        return pd.to_numeric(df[column], errors="coerce").fillna(0.0)

    @staticmethod
    def _apply_allowed_jobs(
        df: pd.DataFrame,
        allowed_job_ids: set[str] | None,
    ) -> pd.DataFrame:
        if allowed_job_ids is None:
            return df.copy()
        if df.empty:
            return df.copy()
        if "job_id" not in df.columns:
            return df.copy()
        return df[df["job_id"].isin(list(allowed_job_ids))].copy()

    def _frames(
        self,
        job_id: str | None,
        allowed_job_ids: set[str] | None = None,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        bronze_df = self._repository.get_bronze(job_id)
        silver_df = self._repository.get_silver(job_id)
        gold_df = self._repository.get_gold(job_id)

        return (
            self._apply_allowed_jobs(bronze_df, allowed_job_ids),
            self._apply_allowed_jobs(silver_df, allowed_job_ids),
            self._apply_allowed_jobs(gold_df, allowed_job_ids),
        )

    def _shortlisted(self, gold_df: pd.DataFrame, threshold: float) -> pd.DataFrame:
        if gold_df.empty:
            return gold_df.copy()
        scores = self._score_series(gold_df)
        return gold_df[scores >= threshold].copy()

    def _accepted_offers(self, offers_df: pd.DataFrame) -> pd.DataFrame:
        if offers_df.empty:
            return offers_df.copy()

        decisions: list[bool] = []
        for row in offers_df.itertuples(index=False):
            candidate_name = str(getattr(row, "candidate_name", ""))
            job_id = str(getattr(row, "job_id", ""))
            document_path = str(getattr(row, "s3_document_path", ""))
            final_score = float(getattr(row, "final_match_score", 0.0) or 0.0)

            acceptance_cutoff = max(35, min(95, int(final_score)))
            roll = _stable_mod(f"{job_id}-{candidate_name}-{document_path}", 100)
            decisions.append(roll < acceptance_cutoff)

        mask = pd.Series(decisions, index=offers_df.index)
        return offers_df[mask].copy()

    @staticmethod
    def _safe_round(value: float, digits: int = 2) -> float:
        return round(float(value), digits)

    @staticmethod
    def _to_float(value: object) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    def screening_yield(
        self,
        job_id: str | None,
        threshold: float | None = None,
        allowed_job_ids: set[str] | None = None,
    ) -> ScreeningYieldResponse:
        active_threshold = threshold or self._settings.default_screening_threshold
        bronze_df, silver_df, gold_df = self._frames(job_id, allowed_job_ids)

        total_screened = int(len(silver_df) if not silver_df.empty else len(bronze_df))
        shortlisted_count = int(len(self._shortlisted(gold_df, active_threshold)))
        screening_yield_pct = (
            (shortlisted_count / total_screened) * 100 if total_screened > 0 else 0.0
        )

        return ScreeningYieldResponse(
            job_id=job_id,
            total_screened=total_screened,
            shortlisted=shortlisted_count,
            screening_yield_pct=self._safe_round(screening_yield_pct),
            threshold=active_threshold,
        )

    def skill_gaps(
        self,
        job_id: str | None,
        required_skills: list[str] | None,
        allowed_job_ids: set[str] | None = None,
    ) -> SkillGapsResponse:
        _, silver_df, _ = self._frames(job_id, allowed_job_ids)

        inferred_required_skills = ACTIVE_JOB_CRITERIA.get(job_id or "", {}).get(
            "required_skills", []
        )
        selected_required_skills = required_skills or list(inferred_required_skills)
        normalized_required = {
            str(skill).strip().lower(): str(skill).strip()
            for skill in selected_required_skills
            if str(skill).strip()
        }

        if not normalized_required:
            return SkillGapsResponse(job_id=job_id, required_skills=[], gaps=[])

        missing_counter: Counter[str] = Counter()
        if not silver_df.empty and "skills" in silver_df.columns:
            required_set = set(normalized_required.keys())
            for raw_skills in silver_df["skills"].tolist():
                missing_skills = required_set - _normalize_skills(raw_skills)
                for missing in missing_skills:
                    missing_counter[missing] += 1

        sorted_gaps = sorted(missing_counter.items(), key=lambda item: (-item[1], item[0]))
        gap_items = [
            SkillGapItem(skill=normalized_required[key], missing_count=count)
            for key, count in sorted_gaps
        ]

        return SkillGapsResponse(
            job_id=job_id,
            required_skills=list(normalized_required.values()),
            gaps=gap_items,
        )

    def quality_metrics(
        self,
        job_id: str | None,
        days: int,
        allowed_job_ids: set[str] | None = None,
    ) -> QualityMetricsResponse:
        _, _, gold_df = self._frames(job_id, allowed_job_ids)
        today = datetime.now(timezone.utc).date()
        start_date = today - timedelta(days=days - 1)

        grouped_scores: dict[str, tuple[float, int]] = {}
        if (
            not gold_df.empty
            and "scored_timestamp" in gold_df.columns
            and "final_match_score" in gold_df.columns
        ):
            metrics_df = pd.DataFrame(
                {
                    "date": _to_datetime(gold_df["scored_timestamp"]).dt.date,
                    "score": self._score_series(gold_df),
                }
            )
            metrics_df = metrics_df.dropna(subset=["date"])
            metrics_df = metrics_df[metrics_df["date"] >= start_date]

            grouped = (
                metrics_df.groupby("date")
                .agg(average_resume_score=("score", "mean"), sample_size=("score", "size"))
                .reset_index()
            )

            for row in grouped.itertuples(index=False):
                grouped_scores[row.date.isoformat()] = (
                    self._safe_round(row.average_resume_score),
                    int(row.sample_size),
                )

        points: list[QualityMetricPoint] = []
        for offset in range(days):
            current_date = start_date + timedelta(days=offset)
            date_key = current_date.isoformat()
            average_resume_score, sample_size = grouped_scores.get(date_key, (0.0, 0))
            points.append(
                QualityMetricPoint(
                    date=date_key,
                    average_resume_score=average_resume_score,
                    sample_size=sample_size,
                )
            )

        return QualityMetricsResponse(job_id=job_id, days=days, points=points)

    def recruiter_time_to_hire(
        self,
        job_id: str | None,
        allowed_job_ids: set[str] | None = None,
    ) -> TimeToHireResponse:
        bronze_df, silver_df, gold_df = self._frames(job_id, allowed_job_ids)

        applications = int(len(bronze_df))
        offers_df = self._shortlisted(gold_df, self._settings.default_offer_threshold)
        hires_df = self._accepted_offers(offers_df)

        durations = pd.Series(dtype="float64")
        if (
            not hires_df.empty
            and not silver_df.empty
            and not bronze_df.empty
            and {"job_id", "s3_document_path"}.issubset(silver_df.columns)
            and {"job_id", "s3_document_path"}.issubset(hires_df.columns)
            and "file_id" in silver_df.columns
            and "file_id" in bronze_df.columns
            and "ingestion_timestamp" in bronze_df.columns
            and "scored_timestamp" in hires_df.columns
        ):
            silver_link = silver_df[["file_id", "job_id", "s3_document_path"]].drop_duplicates()
            hires_link = hires_df[["job_id", "s3_document_path", "scored_timestamp"]].drop_duplicates()
            bronze_link = bronze_df[["file_id", "ingestion_timestamp"]].drop_duplicates()

            merged = silver_link.merge(hires_link, on=["job_id", "s3_document_path"], how="inner")
            merged = merged.merge(bronze_link, on="file_id", how="inner")

            scored_at = _to_datetime(merged["scored_timestamp"])
            ingested_at = _to_datetime(merged["ingestion_timestamp"])
            durations = (scored_at - ingested_at).dt.total_seconds() / 86400
            durations = durations[(durations >= 0) & durations.notna()]

        if durations.empty:
            avg_days = 0.0
            median_days = 0.0
            p90_days = 0.0
        else:
            avg_days = self._safe_round(durations.mean())
            median_days = self._safe_round(durations.median())
            p90_days = self._safe_round(durations.quantile(0.90))

        return TimeToHireResponse(
            job_id=job_id,
            applications=applications,
            offers=int(len(offers_df)),
            hires=int(len(hires_df)),
            average_days_to_hire=avg_days,
            median_days_to_hire=median_days,
            p90_days_to_hire=p90_days,
        )

    def recruiter_source_efficiency(
        self,
        job_id: str | None,
        threshold: float | None,
        allowed_job_ids: set[str] | None = None,
    ) -> SourceEfficiencyResponse:
        active_threshold = threshold or self._settings.default_screening_threshold
        _, silver_df, gold_df = self._frames(job_id, allowed_job_ids)

        score_map: dict[str, float] = {}
        if (
            not gold_df.empty
            and "job_id" in gold_df.columns
            and "s3_document_path" in gold_df.columns
            and "final_match_score" in gold_df.columns
        ):
            for row in gold_df.itertuples(index=False):
                key = f"{getattr(row, 'job_id', '')}|{getattr(row, 's3_document_path', '')}"
                score_map[key] = self._to_float(getattr(row, "final_match_score", 0.0))

        total_counter: Counter[str] = Counter()
        shortlisted_counter: Counter[str] = Counter()

        if not silver_df.empty:
            for row in silver_df.itertuples(index=False):
                row_job = str(getattr(row, "job_id", ""))
                row_path = str(getattr(row, "s3_document_path", ""))
                row_email = str(getattr(row, "email", ""))
                row_name = str(getattr(row, "candidate_name", ""))

                identifier = f"{row_job}-{row_email}-{row_name}-{row_path}"
                source = SOURCE_CHANNELS[_stable_mod(identifier, len(SOURCE_CHANNELS))]
                total_counter[source] += 1

                score = score_map.get(f"{row_job}|{row_path}", 0.0)
                if score >= active_threshold:
                    shortlisted_counter[source] += 1

        source_items = [
            SourceEfficiencyItem(
                source=source,
                total_candidates=total_counter[source],
                shortlisted_candidates=shortlisted_counter[source],
                efficiency_pct=(
                    self._safe_round((shortlisted_counter[source] / total_counter[source]) * 100)
                    if total_counter[source] > 0
                    else 0.0
                ),
            )
            for source in SOURCE_CHANNELS
        ]
        source_items = sorted(source_items, key=lambda item: item.efficiency_pct, reverse=True)

        return SourceEfficiencyResponse(
            job_id=job_id,
            threshold=active_threshold,
            sources=source_items,
        )

    def recruiter_funnel_conversion(
        self,
        job_id: str | None,
        allowed_job_ids: set[str] | None = None,
    ) -> FunnelConversionResponse:
        bronze_df, silver_df, gold_df = self._frames(job_id, allowed_job_ids)

        applied = int(len(bronze_df))
        parsed = int(len(silver_df))
        shortlisted = int(
            len(self._shortlisted(gold_df, self._settings.default_screening_threshold))
        )
        interviews = int(
            len(self._shortlisted(gold_df, self._settings.default_interview_threshold))
        )
        offers_df = self._shortlisted(gold_df, self._settings.default_offer_threshold)
        offers = int(len(offers_df))
        hires = int(len(self._accepted_offers(offers_df)))

        stage_values = [
            ("applied", applied),
            ("parsed", parsed),
            ("shortlisted", shortlisted),
            ("interview", interviews),
            ("offer", offers),
            ("hired", hires),
        ]

        stages: list[FunnelStage] = []
        previous_count = 0
        for index, (stage, count) in enumerate(stage_values):
            if index == 0:
                conversion = 100.0 if count > 0 else 0.0
            else:
                conversion = (count / previous_count) * 100 if previous_count > 0 else 0.0

            stages.append(
                FunnelStage(
                    stage=stage,
                    count=count,
                    conversion_from_previous_pct=self._safe_round(conversion),
                )
            )
            previous_count = count

        return FunnelConversionResponse(job_id=job_id, stages=stages)

    def manager_candidates_in_progress(
        self,
        job_id: str | None,
        min_score: float,
        limit: int,
        allowed_job_ids: set[str] | None = None,
    ) -> CandidatesInProgressResponse:
        _, _, gold_df = self._frames(job_id, allowed_job_ids)
        shortlisted_df = self._shortlisted(gold_df, min_score)

        if shortlisted_df.empty:
            return CandidatesInProgressResponse(job_id=job_id, min_score=min_score, candidates=[])

        ranked_df = shortlisted_df.copy()
        ranked_df["_score"] = self._score_series(ranked_df)
        ranked_df = ranked_df.sort_values("_score", ascending=False).head(limit)

        candidates: list[CandidateInProgress] = []
        for row in ranked_df.itertuples(index=False):
            score = self._to_float(getattr(row, "_score", 0.0))
            if score >= self._settings.default_offer_threshold:
                stage = "offer_discussion"
            elif score >= self._settings.default_interview_threshold:
                stage = "final_interview"
            else:
                stage = "technical_interview"

            candidates.append(
                CandidateInProgress(
                    candidate_name=str(getattr(row, "candidate_name", "Unknown Candidate")),
                    current_role=getattr(row, "current_role", None),
                    job_id=str(getattr(row, "job_id", "")),
                    final_match_score=self._safe_round(score, 1),
                    years_experience=self._safe_round(
                        self._to_float(getattr(row, "years_experience", 0.0)), 1
                    ),
                    stage=stage,
                    s3_document_path=getattr(row, "s3_document_path", None),
                )
            )

        return CandidatesInProgressResponse(
            job_id=job_id,
            min_score=min_score,
            candidates=candidates,
        )

    def manager_quality_of_hire(
        self,
        job_id: str | None,
        allowed_job_ids: set[str] | None = None,
    ) -> QualityOfHireResponse:
        _, _, gold_df = self._frames(job_id, allowed_job_ids)

        offers_df = self._shortlisted(gold_df, self._settings.default_offer_threshold)
        hired_df = self._accepted_offers(offers_df)
        quality_base = hired_df if not hired_df.empty else offers_df
        if quality_base.empty:
            quality_base = self._shortlisted(gold_df, self._settings.default_screening_threshold)

        if quality_base.empty:
            return QualityOfHireResponse(
                job_id=job_id,
                sample_size=0,
                quality_of_hire_score=0.0,
                skill_alignment_score=0.0,
                semantic_fit_score=0.0,
            )

        final_score = self._safe_round(self._score_series(quality_base).mean())
        skill_score = self._safe_round(
            self._score_series(quality_base, column="skill_score").mean()
        )
        semantic_score = self._safe_round(
            self._score_series(quality_base, column="semantic_score").mean()
        )

        quality_of_hire = self._safe_round(
            (final_score * 0.5) + (skill_score * 0.3) + (semantic_score * 0.2)
        )

        return QualityOfHireResponse(
            job_id=job_id,
            sample_size=int(len(quality_base)),
            quality_of_hire_score=quality_of_hire,
            skill_alignment_score=skill_score,
            semantic_fit_score=semantic_score,
        )

    def manager_interview_to_offer(
        self,
        job_id: str | None,
        allowed_job_ids: set[str] | None = None,
    ) -> InterviewToOfferResponse:
        _, _, gold_df = self._frames(job_id, allowed_job_ids)
        interview_count = int(
            len(self._shortlisted(gold_df, self._settings.default_interview_threshold))
        )
        offer_count = int(len(self._shortlisted(gold_df, self._settings.default_offer_threshold)))

        ratio = (offer_count / interview_count) * 100 if interview_count > 0 else 0.0
        return InterviewToOfferResponse(
            job_id=job_id,
            interviews=interview_count,
            offers=offer_count,
            interview_to_offer_ratio_pct=self._safe_round(ratio),
        )

    def executive_cost_per_hire(
        self,
        job_id: str | None,
        sourcing_cost_per_candidate: float,
        interview_cost_per_candidate: float,
        offer_processing_cost: float,
        allowed_job_ids: set[str] | None = None,
    ) -> CostPerHireResponse:
        bronze_df, _, gold_df = self._frames(job_id, allowed_job_ids)

        applied_count = int(len(bronze_df))
        interview_count = int(
            len(self._shortlisted(gold_df, self._settings.default_interview_threshold))
        )
        offers_df = self._shortlisted(gold_df, self._settings.default_offer_threshold)
        offer_count = int(len(offers_df))
        hire_count = int(len(self._accepted_offers(offers_df)))

        sourcing_total = applied_count * sourcing_cost_per_candidate
        interview_total = interview_count * interview_cost_per_candidate
        offer_total = offer_count * offer_processing_cost
        total_cost = sourcing_total + interview_total + offer_total
        cost_per_hire = total_cost / hire_count if hire_count > 0 else total_cost

        return CostPerHireResponse(
            job_id=job_id,
            hires=hire_count,
            total_cost=self._safe_round(total_cost),
            cost_per_hire=self._safe_round(cost_per_hire),
            breakdown=CostBreakdown(
                sourcing_cost_total=self._safe_round(sourcing_total),
                interview_cost_total=self._safe_round(interview_total),
                offer_processing_cost_total=self._safe_round(offer_total),
            ),
        )

    def executive_offer_acceptance_rate(
        self,
        job_id: str | None,
        allowed_job_ids: set[str] | None = None,
    ) -> OfferAcceptanceRateResponse:
        _, _, gold_df = self._frames(job_id, allowed_job_ids)

        offers_df = self._shortlisted(gold_df, self._settings.default_offer_threshold)
        accepted_df = self._accepted_offers(offers_df)

        offer_count = int(len(offers_df))
        accepted_count = int(len(accepted_df))
        acceptance_rate = (accepted_count / offer_count) * 100 if offer_count > 0 else 0.0

        return OfferAcceptanceRateResponse(
            job_id=job_id,
            offers=offer_count,
            accepted=accepted_count,
            offer_acceptance_rate_pct=self._safe_round(acceptance_rate),
        )

    def executive_diversity_metrics(
        self,
        job_id: str | None,
        allowed_job_ids: set[str] | None = None,
    ) -> DiversityMetricsResponse:
        _, silver_df, _ = self._frames(job_id, allowed_job_ids)
        total_candidates = int(len(silver_df))

        if total_candidates == 0:
            bucket = DiversityBucket(group="not_disclosed", count=0, percentage=0.0)
        else:
            bucket = DiversityBucket(group="not_disclosed", count=total_candidates, percentage=100.0)

        note = (
            "Demographic fields are not present in the current ELT outputs, so the API "
            "returns only non-disclosed aggregates until self-reported data is collected."
        )

        return DiversityMetricsResponse(
            job_id=job_id,
            data_available=False,
            note=note,
            gender_distribution=[bucket],
            ethnicity_distribution=[bucket],
            disability_distribution=[bucket],
        )
