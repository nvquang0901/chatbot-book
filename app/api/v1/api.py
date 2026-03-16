from fastapi import APIRouter
from app.api.v1.endpoints import health, chat, admin

api_router = APIRouter()


api_router.include_router(health.router, tags = ["Health"])
api_router.include_router(chat.router, tags = ["Chat"])
api_router.include_router(admin.router, prefix="/admin", tags = ["Admin"])