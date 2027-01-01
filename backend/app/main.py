from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.health import router
from .core.config import Settings


def create_app(settings: Settings) -> FastAPI:
    api = FastAPI(title="FinSight AI", version="0.1.0", debug=False)
    api.state.settings = settings
    api.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin],
                       allow_methods=["GET"])
    api.include_router(router, prefix="/api/v1")
    return api


app = create_app(Settings())
