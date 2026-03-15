import json
from pathlib import Path

import httpx

BASE_URL = "http://127.0.0.1:8011/api/v1"
CONTEXT_PATH = Path(r"c:\0.PROJECT\KenxAIHackathon\AutoRecruitmentIntelligence.Backend\e2e_context.json")


def main() -> None:
    if not CONTEXT_PATH.exists():
        raise SystemExit(f"Missing context file: {CONTEXT_PATH}")

    context = json.loads(CONTEXT_PATH.read_text(encoding="utf-8"))
    applicant_token = context["applicant_token"]
    employer_token = context["employer_token"]
    application_id = context["application_id"]
    job_id = context["job_id"]

    results = {}

    with httpx.Client(timeout=60.0) as client:
        applicant_headers = {"Authorization": f"Bearer {applicant_token}"}
        employer_headers = {"Authorization": f"Bearer {employer_token}"}

        my_apps = client.get(f"{BASE_URL}/applicant/my-applications", headers=applicant_headers)
        results["applicant_my_applications_status"] = my_apps.status_code
        my_apps.raise_for_status()

        apps_json = my_apps.json()
        app_ids = {item.get("application_id") for item in apps_json.get("applications", [])}
        results["application_present_in_my_applications"] = application_id in app_ids

        my_resumes = client.get(f"{BASE_URL}/applicant/my-resumes", headers=applicant_headers)
        results["applicant_my_resumes_status"] = my_resumes.status_code
        my_resumes.raise_for_status()

        resumes_json = my_resumes.json()
        resume_app_ids = {item.get("application_id") for item in resumes_json.get("resumes", [])}
        results["application_present_in_my_resumes"] = application_id in resume_app_ids

        analytics = client.get(
            f"{BASE_URL}/analytics/dashboard/screening-yield",
            headers=employer_headers,
            params={"job_id": job_id},
        )
        results["employer_analytics_status"] = analytics.status_code
        analytics.raise_for_status()

        forbidden_analytics = client.get(
            f"{BASE_URL}/analytics/dashboard/screening-yield",
            headers=applicant_headers,
            params={"job_id": job_id},
        )
        results["applicant_analytics_status"] = forbidden_analytics.status_code

    print(json.dumps(results, indent=2))

    if not all(
        [
            results["applicant_my_applications_status"] == 200,
            results["application_present_in_my_applications"],
            results["applicant_my_resumes_status"] == 200,
            results["application_present_in_my_resumes"],
            results["employer_analytics_status"] == 200,
            results["applicant_analytics_status"] == 403,
        ]
    ):
        raise SystemExit("E2E verification failed.")


if __name__ == "__main__":
    main()
