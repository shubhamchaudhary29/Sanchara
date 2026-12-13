from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.router import router as auth_router
from app.bookings.router import router as bookings_router
from app.core.config import get_settings
from app.core.handlers import register_error_handling
from app.core.headers import security_headers
from app.events.router import movies_router
from app.events.router import router as events_router
from app.health.router import router as health_router
from app.payments.router import router as payments_router
from app.vendors.router import router as vendors_router


def create_app() -> FastAPI:
    settings = get_settings()
    docs = settings.expose_docs
    app = FastAPI(
        title="Sanchara",
        description="Event ticket booking API",
        version="0.1.0",
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )
    register_error_handling(app)
    app.middleware("http")(security_headers)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origin_list,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(events_router)
    app.include_router(movies_router)
    app.include_router(bookings_router)
    app.include_router(payments_router)
    app.include_router(vendors_router)
    return app


app = create_app()
