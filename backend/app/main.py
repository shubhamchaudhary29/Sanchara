from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.bookings.router import router as bookings_router
from app.core.handlers import register_error_handling
from app.events.router import router as events_router
from app.health.router import router as health_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Sanchara",
        description="Event ticket booking API",
        version="0.1.0",
    )
    register_error_handling(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(events_router)
    app.include_router(bookings_router)
    return app


app = create_app()
