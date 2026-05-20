"""
Зависимости роутеров: текущий пользователь и защита эндпоинтов.

Импортируйте в router-модулях:

    from app.api.routers.dependencies import AUTH_REQUIRED, CURRENT_USER_DEPENDENCY

    @router.get("/items", dependencies=AUTH_REQUIRED)
    async def list_items(...): ...

    @router.delete("/{id}", dependencies=AUTH_REQUIRED)
    async def remove(current_user: User = CURRENT_USER_DEPENDENCY): ...
"""

from fastapi import Depends

from app.api.dependencies.auth import get_current_user
from app.models.user import User

CURRENT_USER_DEPENDENCY = Depends(get_current_user)

# Для декоратора @router.*(..., dependencies=AUTH_REQUIRED) — как в company_profiles_router.
AUTH_REQUIRED = [Depends(get_current_user)]
