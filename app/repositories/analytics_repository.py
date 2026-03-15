from __future__ import annotations

import pandas as pd

from app.domain.contracts import CandidateAnalyticsRepository
from app.infrastructure.delta_reader import DeltaTableReader


class DeltaAnalyticsRepository(CandidateAnalyticsRepository):
    BRONZE_TABLE_PATH = "bronze/resume_text"
    SILVER_TABLE_PATH = "silver/parsed_resumes"
    GOLD_TABLE_PATH = "gold/job_matches"

    def __init__(self, table_reader: DeltaTableReader) -> None:
        self._table_reader = table_reader

    @staticmethod
    def _filter_by_job_id(df: pd.DataFrame, job_id: str | None) -> pd.DataFrame:
        if df.empty or not job_id or "job_id" not in df.columns:
            return df.copy()

        return df[df["job_id"] == job_id].copy()

    def get_bronze(self, job_id: str | None = None) -> pd.DataFrame:
        df = self._table_reader.read_table(self.BRONZE_TABLE_PATH)
        return self._filter_by_job_id(df, job_id)

    def get_silver(self, job_id: str | None = None) -> pd.DataFrame:
        df = self._table_reader.read_table(self.SILVER_TABLE_PATH)
        return self._filter_by_job_id(df, job_id)

    def get_gold(self, job_id: str | None = None) -> pd.DataFrame:
        df = self._table_reader.read_table(self.GOLD_TABLE_PATH)
        return self._filter_by_job_id(df, job_id)
