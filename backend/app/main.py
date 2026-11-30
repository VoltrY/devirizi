from __future__ import annotations

import logging

from fastapi import FastAPI
from sqlalchemy import text

from . import errors
from .db import engine
from .routes import assets, auth, handovers, members, misc, projects

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(
    title="Devirİzi API",
    version="1.0.0",
    description="Kurumsal dijital varlık, erişim ve iş sürekliliği yönetimi. "
    "Üçüncü taraf platformlarda erişim kaldırmaz; doğrulamalar insan beyanıdır.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
errors.install(app)

for r in (auth.router, members.router, projects.router, assets.router, handovers.router, misc.router):
    app.include_router(r, prefix="/api")


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    if request.url.path.startswith("/api/") and not request.url.path.startswith("/api/docs"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.get("/api/health", tags=["Genel"])
def health():
    with engine.connect() as conn:
        conn.execute(text("select 1"))
    return {"status": "ok"}
