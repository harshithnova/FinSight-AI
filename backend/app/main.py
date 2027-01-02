from .api import verification
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from .api import documents, comparison, facts, library, research, publications
from .api.health import router
from .core.config import Settings


def create_app(settings: Settings) -> FastAPI:
    api = FastAPI(title="FinSight AI", version="0.1.0", debug=False)
    api.state.settings = settings

    @api.middleware("http")
    async def research_limit(request, call_next):
        if request.method == "POST" and request.url.path.rstrip("/") == "/api/v1/research":
            length = request.headers.get("content-length", "")
            if not length.isdecimal() or len(length)>5 or int(length)>8192:
                return library.failure(413, "request_too_large", "Send up to 8 KiB of JSON.")
        return await call_next(request)
    api.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin],
                       allow_methods=["GET","POST"], allow_headers=["Content-Type"])
    api.include_router(router, prefix="/api/v1")
    api.include_router(library.router, prefix="/api/v1")
    api.add_exception_handler(library.LibraryError, library.unavailable)
    api.add_exception_handler(RequestValidationError, library.invalid)
    api.include_router(facts.router, prefix="/api/v1")
    api.include_router(comparison.router, prefix="/api/v1")
    api.include_router(research.router, prefix="/api/v1")
    api.include_router(publications.router, prefix="/api/v1")

    @api.exception_handler(publications.PublicationError)
    async def publication_error(request, exc):
        return library.failure(exc.code, "publication_error", exc.message)

    api.include_router(verification.router, prefix="/api/v1")
    api.include_router(documents.router, prefix="/api/v1")
    api.add_exception_handler(documents.UploadError, documents.error_handler)
    return api


app = create_app(Settings())
