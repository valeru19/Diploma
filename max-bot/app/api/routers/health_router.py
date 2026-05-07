from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict:
    """Health-check для Docker и внешнего мониторинга runtime-контейнера."""

    return {"status": "ok"}
