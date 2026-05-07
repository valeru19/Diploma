from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI

from app.api.routers.broadcast_router import router as broadcast_router
from app.api.routers.chat_router import router as chat_router
from app.api.routers.delivery_router import router as delivery_router
from app.api.routers.health_router import router as health_router
from app.api.routers.message_router import router as message_router
from app.api.rate_limiter import configure_rate_limiter
from app.core.container import create_container
from app.core.lifespan import build_lifespan

# main.py: тонкая точка входа приложения (wiring и запуск).
container = create_container()
app = FastAPI(title="MAX Broadcast Bot", version="2.0.0", lifespan=build_lifespan(container))
configure_rate_limiter(app)
setup_dishka(container, app)
app.include_router(broadcast_router)
app.include_router(delivery_router)
app.include_router(chat_router)
app.include_router(message_router)
app.include_router(health_router)
