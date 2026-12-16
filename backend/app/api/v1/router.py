from __future__ import annotations

from fastapi import APIRouter

from backend.app.api.v1 import chat, garage, health, obd

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(chat.router)
api_v1_router.include_router(garage.router)
api_v1_router.include_router(obd.router)
