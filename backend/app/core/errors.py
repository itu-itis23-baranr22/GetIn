"""Ortak hata formatı: application/problem+json (RFC 9457) ve makine-okur `code` alanı.

Tüm hata yanıtları buradan geçer: `ApiError`, FastAPI'nin doğrulama hatası (422),
Starlette HTTP hataları (404, 405, ...) ve beklenmeyen hatalar (500).
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic.alias_generators import to_camel
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_JSON = "application/problem+json"
VALIDATION_TITLE = "Invalid input"
VALIDATION_DETAIL = "Some fields are invalid. Correct them and try again."

logger = logging.getLogger(__name__)

# Starlette'in kendi ürettiği HTTP hataları için kod ve başlık.
_HTTP_STATUS_CODES: dict[int, tuple[str, str]] = {
    401: ("UNAUTHENTICATED", "Sign-in required"),
    403: ("FORBIDDEN", "Not allowed"),
    404: ("NOT_FOUND", "Not found"),
    405: ("METHOD_NOT_ALLOWED", "Method not allowed"),
}


class ApiError(Exception):
    """İş kurallarından fırlatılan, problem+json olarak dönen hata."""

    def __init__(
        self,
        status: int,
        code: str,
        title: str,
        detail: str | None = None,
        *,
        errors: list[dict[str, str]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail or title)
        self.status = status
        self.code = code
        self.title = title
        self.detail = detail
        self.errors = errors
        self.headers = headers


def unauthenticated() -> ApiError:
    """Oturum yok ya da geçersiz: token'ı olmayan, süresi dolmuş, iptal edilmiş ya da silinmiş
    hesaba ait istek (bkz. api/deps.py)."""
    return ApiError(
        401,
        "UNAUTHENTICATED",
        "Sign-in required",
        "Sign in to continue.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def validation_failed(field: str, message: str) -> ApiError:
    """Veritabanına bakmayı gerektiren bir doğrulama hatası (ör. bilinmeyen kategori).

    Gövde FastAPI'nin 422 yanıtıyla aynıdır; `field` camelCase ve noktalı yoldur
    (`interests.1.categoryId`).
    """
    return ApiError(
        422,
        "VALIDATION_FAILED",
        VALIDATION_TITLE,
        VALIDATION_DETAIL,
        errors=[{"field": field, "code": "value_error", "message": message}],
    )


def field_error(field: str, code: str, message: str) -> RequestValidationError:
    """İş kuralından doğan alan hatası; şema hatalarıyla aynı 422 biçiminde döner.

    Kullanım: `raise field_error("startTime", "start_time_in_past", "...")`.
    `field` noktayla ayrılabilir (ör. "location.lat").
    """
    return RequestValidationError(
        [{"loc": ("body", *field.split(".")), "msg": message, "type": code}]
    )


def problem_response(
    request: Request,
    status: int,
    code: str,
    title: str,
    detail: str | None = None,
    *,
    errors: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": title,
        "status": status,
        "code": code,
        "instance": request.url.path,
    }
    if detail:
        body["detail"] = detail
    if errors is not None:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON, headers=headers)


def _field_error(error: dict[str, Any]) -> dict[str, str]:
    location = list(error.get("loc", ()))
    if location and location[0] in ("body", "query", "path", "header", "cookie"):
        location = location[1:]
    message = str(error.get("msg", "Invalid value"))
    # Kendi doğrulayıcılarımızın mesajları "Value error, ..." önekiyle gelir.
    message = message.removeprefix("Value error, ")
    # Varsayılan değerin doğrulanmasında Pydantic alias yerine alan adını verir (is_adult);
    # API her yerde camelCase kullandığı için adlar camelCase'e çevrilir.
    parts = [to_camel(part) if isinstance(part, str) else str(part) for part in location]
    return {
        "field": ".".join(parts) or "body",
        "code": str(error.get("type", "invalid")),
        "message": message,
    }


async def _api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return problem_response(
        request,
        exc.status,
        exc.code,
        exc.title,
        exc.detail,
        errors=exc.errors,
        headers=exc.headers,
    )


async def _validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return problem_response(
        request,
        422,
        "VALIDATION_FAILED",
        VALIDATION_TITLE,
        VALIDATION_DETAIL,
        errors=[_field_error(error) for error in exc.errors()],
    )


async def _http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code, title = _HTTP_STATUS_CODES.get(exc.status_code, ("HTTP_ERROR", "Request failed"))
    detail = exc.detail if isinstance(exc.detail, str) and exc.detail != title else None
    return problem_response(
        request, exc.status_code, code, title, detail, headers=getattr(exc, "headers", None)
    )


async def _unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return problem_response(
        request,
        500,
        "INTERNAL_ERROR",
        "Internal error",
        "Something went wrong on our side. Please try again later.",
    )


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(Exception, _unexpected_error_handler)
