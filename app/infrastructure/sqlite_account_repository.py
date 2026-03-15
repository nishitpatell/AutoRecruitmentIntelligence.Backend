from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.domain.models import ApplicationRecord, AuthenticatedUser, UploadEventRecord


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteAccountRepository:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize_schema(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_job_access (
                    user_id TEXT NOT NULL,
                    job_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, job_id)
                );

                CREATE TABLE IF NOT EXISTS applications (
                    application_id TEXT PRIMARY KEY,
                    applicant_user_id TEXT NOT NULL,
                    uploader_user_id TEXT NOT NULL,
                    job_id TEXT NOT NULL,
                    candidate_name TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS upload_events (
                    event_id TEXT PRIMARY KEY,
                    application_id TEXT NOT NULL,
                    uploader_user_id TEXT NOT NULL,
                    applicant_user_id TEXT NOT NULL,
                    job_id TEXT NOT NULL,
                    candidate_name TEXT NOT NULL,
                    local_file_path TEXT NOT NULL,
                    stored_file_name TEXT NOT NULL,
                    upload_timestamp TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> AuthenticatedUser:
        return AuthenticatedUser(
            user_id=row["user_id"],
            email=row["email"],
            full_name=row["full_name"],
            role=row["role"],
            is_active=bool(row["is_active"]),
        )

    @staticmethod
    def _row_to_application(row: sqlite3.Row) -> ApplicationRecord:
        return ApplicationRecord(
            application_id=row["application_id"],
            applicant_user_id=row["applicant_user_id"],
            uploader_user_id=row["uploader_user_id"],
            job_id=row["job_id"],
            candidate_name=row["candidate_name"],
            created_at=row["created_at"],
        )

    @staticmethod
    def _row_to_upload_event(row: sqlite3.Row) -> UploadEventRecord:
        return UploadEventRecord(
            event_id=row["event_id"],
            application_id=row["application_id"],
            uploader_user_id=row["uploader_user_id"],
            applicant_user_id=row["applicant_user_id"],
            job_id=row["job_id"],
            candidate_name=row["candidate_name"],
            local_file_path=row["local_file_path"],
            stored_file_name=row["stored_file_name"],
            upload_timestamp=row["upload_timestamp"],
        )

    def create_user(
        self,
        email: str,
        full_name: str,
        role: str,
        password_hash: str,
    ) -> AuthenticatedUser:
        user_id = str(uuid.uuid4())
        now = _utc_now_iso()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO users (user_id, email, full_name, role, password_hash, is_active, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (user_id, email.lower(), full_name, role, password_hash, now, now),
            )

            created_row = connection.execute(
                "SELECT user_id, email, full_name, role, is_active FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()

        if created_row is None:
            raise RuntimeError("Failed to create user record.")

        return self._row_to_user(created_row)

    def get_user_by_email(self, email: str) -> AuthenticatedUser | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT user_id, email, full_name, role, is_active FROM users WHERE lower(email) = lower(?)",
                (email,),
            ).fetchone()

        return self._row_to_user(row) if row else None

    def get_user_by_id(self, user_id: str) -> AuthenticatedUser | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT user_id, email, full_name, role, is_active FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()

        return self._row_to_user(row) if row else None

    def get_password_hash(self, user_id: str) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT password_hash FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()

        return row["password_hash"] if row else None

    def set_job_access(self, user_id: str, job_ids: list[str]) -> None:
        normalized_job_ids = sorted({job_id.strip() for job_id in job_ids if job_id.strip()})
        now = _utc_now_iso()

        with self._connect() as connection:
            connection.execute("DELETE FROM user_job_access WHERE user_id = ?", (user_id,))
            connection.executemany(
                "INSERT OR IGNORE INTO user_job_access (user_id, job_id, created_at) VALUES (?, ?, ?)",
                [(user_id, job_id, now) for job_id in normalized_job_ids],
            )

    def add_job_access(self, user_id: str, job_id: str) -> None:
        job = job_id.strip()
        if not job:
            return

        with self._connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO user_job_access (user_id, job_id, created_at) VALUES (?, ?, ?)",
                (user_id, job, _utc_now_iso()),
            )

    def list_job_access(self, user_id: str) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT job_id FROM user_job_access WHERE user_id = ? ORDER BY job_id ASC",
                (user_id,),
            ).fetchall()

        return [row["job_id"] for row in rows]

    def create_application(
        self,
        applicant_user_id: str,
        uploader_user_id: str,
        job_id: str,
        candidate_name: str,
    ) -> ApplicationRecord:
        application_id = str(uuid.uuid4())
        created_at = _utc_now_iso()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO applications (application_id, applicant_user_id, uploader_user_id, job_id, candidate_name, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (application_id, applicant_user_id, uploader_user_id, job_id, candidate_name, created_at),
            )

            row = connection.execute(
                """
                SELECT application_id, applicant_user_id, uploader_user_id, job_id, candidate_name, created_at
                FROM applications WHERE application_id = ?
                """,
                (application_id,),
            ).fetchone()

        if row is None:
            raise RuntimeError("Failed to create application record.")

        return self._row_to_application(row)

    def get_application(self, application_id: str) -> ApplicationRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT application_id, applicant_user_id, uploader_user_id, job_id, candidate_name, created_at
                FROM applications WHERE application_id = ?
                """,
                (application_id,),
            ).fetchone()

        return self._row_to_application(row) if row else None

    def list_applications_for_applicant(self, applicant_user_id: str) -> list[ApplicationRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT application_id, applicant_user_id, uploader_user_id, job_id, candidate_name, created_at
                FROM applications
                WHERE applicant_user_id = ?
                ORDER BY created_at DESC
                """,
                (applicant_user_id,),
            ).fetchall()

        return [self._row_to_application(row) for row in rows]

    def record_upload_event(
        self,
        application_id: str,
        uploader_user_id: str,
        applicant_user_id: str,
        job_id: str,
        candidate_name: str,
        local_file_path: str,
        stored_file_name: str,
    ) -> UploadEventRecord:
        event_id = str(uuid.uuid4())
        upload_timestamp = _utc_now_iso()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO upload_events (
                    event_id, application_id, uploader_user_id, applicant_user_id,
                    job_id, candidate_name, local_file_path, stored_file_name, upload_timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    application_id,
                    uploader_user_id,
                    applicant_user_id,
                    job_id,
                    candidate_name,
                    local_file_path,
                    stored_file_name,
                    upload_timestamp,
                ),
            )

            row = connection.execute(
                """
                SELECT event_id, application_id, uploader_user_id, applicant_user_id,
                       job_id, candidate_name, local_file_path, stored_file_name, upload_timestamp
                FROM upload_events
                WHERE event_id = ?
                """,
                (event_id,),
            ).fetchone()

        if row is None:
            raise RuntimeError("Failed to create upload event record.")

        return self._row_to_upload_event(row)

    def list_upload_events_for_applicant(self, applicant_user_id: str) -> list[UploadEventRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT event_id, application_id, uploader_user_id, applicant_user_id,
                       job_id, candidate_name, local_file_path, stored_file_name, upload_timestamp
                FROM upload_events
                WHERE applicant_user_id = ?
                ORDER BY upload_timestamp DESC
                """,
                (applicant_user_id,),
            ).fetchall()

        return [self._row_to_upload_event(row) for row in rows]
