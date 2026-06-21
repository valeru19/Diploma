"""
Агрегатор HTTP-роутеров: публичные и защищённые группы.

main.py подключает только api_router.
"""

from fastapi import APIRouter

from app.api.dependencies.roles import DEAN_REQUIRED, STUDENT_REQUIRED
from app.api.routers.auth_router import router as auth_router
from app.api.routers.broadcast_router import router as broadcast_router
from app.api.routers.chat_router import router as chat_router
from app.api.routers.dean_certificate_request_router import router as dean_certificate_request_router
from app.api.routers.delivery_router import router as delivery_router
from app.api.routers.health_router import router as health_router
from app.api.routers.media_router import router as media_router
from app.api.routers.message_router import router as message_router
from app.api.routers.student_auth_router import router as student_auth_router
from app.api.routers.student_router import router as student_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(student_auth_router)
api_router.include_router(health_router)

dean_protected_router = APIRouter(dependencies=DEAN_REQUIRED)
dean_protected_router.include_router(broadcast_router)
dean_protected_router.include_router(delivery_router)
dean_protected_router.include_router(chat_router)
dean_protected_router.include_router(message_router)
dean_protected_router.include_router(media_router)
dean_protected_router.include_router(dean_certificate_request_router)

student_protected_router = APIRouter(dependencies=STUDENT_REQUIRED)
student_protected_router.include_router(student_router)

api_router.include_router(dean_protected_router)
api_router.include_router(student_protected_router)
