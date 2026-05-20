"""
OpenAPI: схема Bearer JWT и замки на защищённых путях (Swagger Authorize).

Токен получают через POST /auth/max/token, затем вводят в Authorize без префикса «Bearer ».
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

BEARER_SECURITY_SCHEME_NAME = "BearerAuth"

# Пути без замка (логин, health, session-probe).
_PUBLIC_PATH_SUFFIXES = (
    "/auth/max/init",
    "/auth/max/password",
    "/auth/max/token",
    "/auth/max/session-probe",
    "/health",
    "/health/live",
    "/health/ready",
)


def configure_openapi_bearer_security(app: FastAPI) -> None:
    """Подменяет app.openapi: HTTP Bearer + security на защищённых операциях."""

    def custom_openapi():
        if app.openapi_schema is not None:
            return app.openapi_schema

        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        components = schema.setdefault("components", {})
        schemes = components.setdefault("securitySchemes", {})
        schemes[BEARER_SECURITY_SCHEME_NAME] = {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": (
                "JWT из POST /auth/max/token (поле access_token). "
                "В Authorize вставьте только токен, без префикса Bearer."
            ),
        }

        for path, path_item in schema.get("paths", {}).items():
            if any(path.endswith(suffix) or path == suffix for suffix in _PUBLIC_PATH_SUFFIXES):
                continue
            for method, operation in path_item.items():
                if method in ("get", "post", "put", "patch", "delete", "options", "head") and isinstance(
                    operation, dict
                ):
                    operation["security"] = [{BEARER_SECURITY_SCHEME_NAME: []}]

        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
