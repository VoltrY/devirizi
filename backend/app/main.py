from __future__ import annotations

import logging
import re
import uuid

from fastapi import FastAPI, Request
from sqlalchemy import text

from . import errors
from .config import settings
from .db import engine
from .routes import assets, auth, handovers, members, misc, projects

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

if settings.env == "production" and not settings.cookie_secure:
    raise RuntimeError("Üretim ortamında COOKIE_SECURE=true olmalıdır (HTTPS zorunlu).")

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

_SAFE_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


@app.middleware("http")
async def request_id_and_headers(request: Request, call_next):
    incoming = request.headers.get("x-request-id", "")
    request.state.request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex[:16]
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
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
