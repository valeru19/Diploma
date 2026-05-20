"""
Агрегатор HTTP-роутеров: публичные и защищённые группы.

main.py подключает только api_router.
"""

from fastapi import APIRouter

from app.api.routers.auth_router import router as auth_router
from app.api.routers.broadcast_router import router as broadcast_router
from app.api.routers.chat_router import router as chat_router
from app.api.routers.delivery_router import router as delivery_router
from app.api.routers.dependencies import AUTH_REQUIRED
from app.api.routers.health_router import router as health_router
from app.api.routers.media_router import router as media_router
from app.api.routers.message_router import router as message_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(health_router)

protected_router = APIRouter(dependencies=AUTH_REQUIRED)
protected_router.include_router(broadcast_router)
protected_router.include_router(delivery_router)
protected_router.include_router(chat_router)
protected_router.include_router(message_router)
protected_router.include_router(media_router)

api_router.include_router(protected_router)
