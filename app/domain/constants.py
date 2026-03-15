from __future__ import annotations

ACTIVE_JOB_CRITERIA: dict[str, dict[str, object]] = {
    "JOB-DE-001": {
        "min_experience": 3.0,
        "required_skills": ["SQL", "Snowflake", "DBT"],
        "description": (
            "We are looking for a Data Engineer with experience building scalable data pipelines. "
            "The ideal candidate should have strong skills in SQL, Snowflake, and DBT."
        ),
    },
    "JOB-AZURE-002": {
        "min_experience": 5.0,
        "required_skills": ["Azure", "Data Factory", "PySpark", "Databricks"],
        "description": (
            "Seeking a Senior Azure Data Engineer to build cloud data solutions with Azure Data Factory, "
            "Databricks, PySpark, and Delta Lake."
        ),
    },
}

SOURCE_CHANNELS: tuple[str, ...] = (
    "LinkedIn",
    "Direct Website",
    "Referral",
    "Job Board",
    "Agency",
)

ROLE_EMPLOYER = "employer"
ROLE_APPLICANT = "applicant"
SUPPORTED_ROLES: tuple[str, str] = (ROLE_EMPLOYER, ROLE_APPLICANT)

LEGACY_OWNER = "legacy_unattributed"
