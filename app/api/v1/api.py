from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.routes.applicant import router as applicant_router
from app.api.v1.routes.analytics import router as analytics_router
from app.api.v1.routes.auth import router as auth_router
from app.api.v1.routes.health import router as health_router
from app.api.v1.routes.uploads import router as uploads_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(uploads_router)
api_router.include_router(analytics_router)
api_router.include_router(applicant_router)
