from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(Exception):
    """Tutarlı hata gövdesi: {"error": {"code", "message", ...}} (A-02, K-08)."""

    def __init__(self, status: int, code: str, message: str, **extra: Any):
        self.status = status
        self.code = code
        self.message = message
        self.extra = extra


FIELD_LABELS = {
    "name": "Ad",
    "kind": "Tür",
    "project_id": "Proje",
    "primary_owner_id": "Birincil sorumlu",
    "title": "Başlık",
    "due_date": "Son tarih",
    "asset_ids": "Varlıklar",
    "from_user_id": "Devreden",
    "to_user_id": "Devralan",
    "reason": "Gerekçe",
    "email": "E-posta",
    "password": "Parola",
    "display_name": "Ad soyad",
    "role": "Rol",
    "code": "Kod",
}


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse({"error": {"code": exc.code, "message": exc.message, **exc.extra}}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        fields = []
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
            field = loc[0] if loc else ""
            fields.append({"field": field, "message": err.get("msg", "")})
        names = ", ".join(sorted({FIELD_LABELS.get(f["field"], f["field"]) for f in fields if f["field"]}))
        message = f"Geçersiz veya eksik alan: {names}." if names else "İstek gövdesi geçersiz."
        return JSONResponse(
            {"error": {"code": "validation_error", "message": message, "fields": fields}}, status_code=422
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        message = {404: "Kayıt bulunamadı.", 405: "Yöntem desteklenmiyor."}.get(exc.status_code, str(exc.detail))
        return JSONResponse({"error": {"code": f"http_{exc.status_code}", "message": message}}, status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception):  # pragma: no cover - savunma amaçlı
        import logging

        logging.getLogger("devirizi").exception("Beklenmeyen hata", exc_info=exc)
        return JSONResponse(
            {"error": {"code": "internal_error", "message": "Beklenmeyen bir hata oluştu. İşlem kaydedilmedi."}},
            status_code=500,
        )
