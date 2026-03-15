import json
import uuid
from pathlib import Path

import httpx

BASE_URL = "http://127.0.0.1:8011/api/v1"
RESUME_PATH = Path(r"c:\0.PROJECT\KenxAIHackathon\DataPipeLine\sample_resume4.pdf")
CONTEXT_PATH = Path(r"c:\0.PROJECT\KenxAIHackathon\AutoRecruitmentIntelligence.Backend\e2e_context.json")


def main() -> None:
    if not RESUME_PATH.exists():
        raise SystemExit(f"Missing resume file: {RESUME_PATH}")

    applicant_email = f"applicant.{uuid.uuid4().hex[:8]}@example.com"
    employer_email = f"employer.{uuid.uuid4().hex[:8]}@example.com"
    password = "Password123!"

    context = {
        "applicant_email": applicant_email,
        "employer_email": employer_email,
        "password": password,
    }

    with httpx.Client(timeout=90.0) as client:
        health = client.get(f"{BASE_URL}/health/live")
        print("health", health.status_code)
        health.raise_for_status()

        applicant_register = client.post(
            f"{BASE_URL}/auth/register",
            json={
                "email": applicant_email,
                "password": password,
                "full_name": "Applicant E2E",
                "role": "applicant",
                "job_ids": [],
            },
        )
        print("applicant_register", applicant_register.status_code)
        print(applicant_register.text)
        applicant_register.raise_for_status()

        employer_register = client.post(
            f"{BASE_URL}/auth/register",
            json={
                "email": employer_email,
                "password": password,
                "full_name": "Employer E2E",
                "role": "employer",
                "job_ids": ["JOB-DE-001"],
            },
        )
        print("employer_register", employer_register.status_code)
        print(employer_register.text)
        employer_register.raise_for_status()

        applicant_json = applicant_register.json()
        employer_json = employer_register.json()

        applicant_token = applicant_json["access_token"]
        applicant_user_id = applicant_json["user"]["user_id"]
        employer_token = employer_json["access_token"]
        employer_user_id = employer_json["user"]["user_id"]

        with RESUME_PATH.open("rb") as file_obj:
            upload_response = client.post(
                f"{BASE_URL}/resumes/upload",
                headers={"Authorization": f"Bearer {employer_token}"},
                data={
                    "candidate_name": "Applicant E2E",
                    "job_id": "JOB-DE-001",
                    "applicant_user_id": applicant_user_id,
                },
                files={"file": (RESUME_PATH.name, file_obj, "application/pdf")},
            )

        print("upload", upload_response.status_code)
        print(upload_response.text)
        upload_response.raise_for_status()

        upload_json = upload_response.json()

    context.update(
        {
            "applicant_user_id": applicant_user_id,
            "employer_user_id": employer_user_id,
            "applicant_token": applicant_token,
            "employer_token": employer_token,
            "application_id": upload_json["application_id"],
            "job_id": upload_json["job_id"],
            "stored_file_path": upload_json["stored_file_path"],
            "stored_file_name": upload_json["stored_file_name"],
        }
    )

    CONTEXT_PATH.write_text(json.dumps(context, indent=2), encoding="utf-8")
    print("context_saved", CONTEXT_PATH)


if __name__ == "__main__":
    main()
