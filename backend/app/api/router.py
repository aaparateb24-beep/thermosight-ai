from fastapi import APIRouter

from app.api.routes import (
    anomaly,
    assistant,
    auth,
    comparisons,
    dashboard,
    datasets,
    equipment,
    explainability,
    features,
    images,
    inspections,
    ml,
    processing,
    reports,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(dashboard.router)
api_router.include_router(equipment.router)
api_router.include_router(inspections.router)
api_router.include_router(images.router)
api_router.include_router(processing.router)
api_router.include_router(features.router)
api_router.include_router(datasets.router)
api_router.include_router(ml.router)
api_router.include_router(anomaly.router)
api_router.include_router(explainability.router)
api_router.include_router(comparisons.router)
api_router.include_router(assistant.router)
api_router.include_router(reports.router)
