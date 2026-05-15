from fastapi import FastAPI

from aciquery.core.config import settings
from aciquery.middleware.audit import audit_log_middleware
from aciquery.routers import ai, apic_sites, audit, business, cache, debug, health, web


def create_app() -> FastAPI:
    app = FastAPI(title=settings.APP_NAME)

    app.middleware("http")(audit_log_middleware)

    app.include_router(web.router)
    app.include_router(health.router)
    app.include_router(business.router)
    app.include_router(audit.router)
    app.include_router(cache.router)
    app.include_router(debug.router)
    app.include_router(apic_sites.router)
    app.include_router(ai.router)

    return app


app = create_app()
