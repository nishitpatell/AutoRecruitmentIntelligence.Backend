# AutoRecruitmentIntelligence.Backend

FastAPI backend for authenticated resume ingestion and role-scoped recruitment analytics.

## Architecture

Layered architecture (SOLID-oriented):

- `app/api`: route handlers and dependency wiring
- `app/services`: business logic
- `app/repositories`: analytics data access
- `app/infrastructure`: Delta/ingest/auth adapters
- `app/domain`: contracts, constants, models
- `app/schemas`: API request/response contracts
- `app/core`: configuration

## End-to-End Flow

1. User registers/logs in (`applicant` or `employer`) and receives JWT.
2. Authenticated upload hits `POST /api/v1/resumes/upload`.
3. Backend saves PDF in the same folder as `DataPipeLine/ingest.py`.
4. Backend creates `application_id` + upload audit row in SQLite.
5. Backend queues the file via `upload_raw_resume(..., metadata=...)`.
6. Pipeline moves file from `ingestion/pending` to `archive` and writes Bronze.
7. Bronze metadata (`application_id`, uploader/applicant IDs) propagates to Silver and Gold.
8. Employer analytics are scoped to assigned jobs; applicants can fetch only their own submissions.

## Roles

- `applicant`
	- Can upload own resumes.
	- Can access own applications/resumes endpoints.
- `employer`
	- Can view analytics for assigned `job_id` values only.
	- Can upload on behalf of an applicant (requires `applicant_user_id`).

## Environment

Create or update `.env` in backend folder:

```env
PROJECT_NAME=AutoRecruitmentIntelligence Backend
API_PREFIX=/api/v1

MINIO_ENDPOINT=http://localhost:9000
MINIO_ACCESS_KEY=admin
MINIO_SECRET_KEY=password123
BUCKET_NAME=resume-lake

SQLITE_DB_PATH=recruitment.db
JWT_SECRET_KEY=change-this-secret-in-env
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=1440
```

## Install & Run

```bash
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

## API Endpoints

### Health
- `GET /api/v1/health/live`

### Auth
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `PUT /api/v1/auth/me/job-access` (employer)

### Resume Upload
- `POST /api/v1/resumes/upload` (authenticated)
	- form-data:
		- `candidate_name` (required)
		- `job_id` (required)
		- `file` (required, PDF)
		- `applicant_user_id` (optional; required when uploader is employer)

### Applicant Self-Service
- `GET /api/v1/applicant/my-applications`
- `GET /api/v1/applicant/my-resumes`

### Employer Analytics (authenticated employer only)
- `GET /api/v1/analytics/dashboard/screening-yield`
- `GET /api/v1/analytics/dashboard/skill-gaps`
- `GET /api/v1/analytics/dashboard/quality-metrics`
- `GET /api/v1/analytics/recruiter/time-to-hire`
- `GET /api/v1/analytics/recruiter/source-efficiency`
- `GET /api/v1/analytics/recruiter/funnel-conversion`
- `GET /api/v1/analytics/manager/candidates-in-progress`
- `GET /api/v1/analytics/manager/quality-of-hire`
- `GET /api/v1/analytics/manager/interview-to-offer`
- `GET /api/v1/analytics/executive/cost-per-hire`
- `GET /api/v1/analytics/executive/offer-acceptance-rate`
- `GET /api/v1/analytics/executive/diversity-metrics`

## Notes

- SQLite stores auth/accounts, job access, applications, and upload audit events.
- Delta tables remain the source for analytics and processing status.
- Existing legacy pipeline records without ownership metadata continue to work.
