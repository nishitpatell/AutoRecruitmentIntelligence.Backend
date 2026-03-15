from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _parse_cors_origins(raw_value: str | None) -> tuple[str, ...]:
    if not raw_value:
        return ("*",)

    values = tuple(origin.strip() for origin in raw_value.split(",") if origin.strip())
    return values or ("*",)


@dataclass(frozen=True)
class Settings:
    project_name: str
    api_prefix: str
    minio_endpoint: str
    minio_access_key: str
    minio_secret_key: str
    bucket_name: str
    cors_origins: tuple[str, ...]
    default_screening_threshold: float
    default_interview_threshold: float
    default_offer_threshold: float
    sqlite_db_path: str
    jwt_secret_key: str
    jwt_algorithm: str
    jwt_expire_minutes: int

    @property
    def workspace_root(self) -> Path:
        return Path(__file__).resolve().parents[3]

    @property
    def backend_root(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def pipeline_dir(self) -> Path:
        return self.workspace_root / "DataPipeLine"

    @property
    def ingest_script_path(self) -> Path:
        return self.pipeline_dir / "ingest.py"

    @property
    def upload_dir(self) -> Path:
        return self.ingest_script_path.parent

    @property
    def local_lake_root(self) -> Path:
        return self.pipeline_dir / "data_lake" / self.bucket_name

    @property
    def sqlite_db_file(self) -> Path:
        return self.backend_root / self.sqlite_db_path

    @property
    def storage_options(self) -> dict[str, str]:
        options = {
            "AWS_REGION": "us-east-1",
            "AWS_S3_ALLOW_UNSAFE_RENAME": "true",
            "AWS_ALLOW_HTTP": "true",
        }
        if self.minio_access_key:
            options["AWS_ACCESS_KEY_ID"] = self.minio_access_key
        if self.minio_secret_key:
            options["AWS_SECRET_ACCESS_KEY"] = self.minio_secret_key
        if self.minio_endpoint:
            options["AWS_ENDPOINT_URL"] = self.minio_endpoint
        return options


@lru_cache
def get_settings() -> Settings:
    return Settings(
        project_name=os.getenv("PROJECT_NAME", "AutoRecruitmentIntelligence Backend"),
        api_prefix=os.getenv("API_PREFIX", "/api/v1"),
        minio_endpoint=os.getenv("MINIO_ENDPOINT", "http://localhost:9000"),
        minio_access_key=os.getenv("MINIO_ACCESS_KEY", ""),
        minio_secret_key=os.getenv("MINIO_SECRET_KEY", ""),
        bucket_name=os.getenv("BUCKET_NAME", "resume-lake"),
        cors_origins=_parse_cors_origins(os.getenv("CORS_ORIGINS")),
        default_screening_threshold=float(os.getenv("DEFAULT_SCREENING_THRESHOLD", "70")),
        default_interview_threshold=float(os.getenv("DEFAULT_INTERVIEW_THRESHOLD", "80")),
        default_offer_threshold=float(os.getenv("DEFAULT_OFFER_THRESHOLD", "88")),
        sqlite_db_path=os.getenv("SQLITE_DB_PATH", "recruitment.db"),
        jwt_secret_key=os.getenv("JWT_SECRET_KEY", "change-this-secret-in-env"),
        jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
        jwt_expire_minutes=int(os.getenv("JWT_EXPIRE_MINUTES", "1440")),
    )
