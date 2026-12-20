"""Security headers and safe public error responses."""

import psycopg
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse, RedirectResponse

from limousine.domain.accounts import AccessDenied
from limousine.domain.attachments import (
    MAX_ATTACHMENT_BYTES,
    AttachmentNameConflict,
    AttachmentNameError,
    ImageDimensionsTooLarge,
)
from limousine.domain.categories import CategoryConflict, CategoryInUse, SimilarCategory
from limousine.domain.drivers import DriverValidationError
from limousine.domain.vehicles import DomainError, NotFound, VehicleNumberInUse
from limousine.infrastructure.attachments import AttachmentTooLarge

from .security import AuthenticationRequired


# Match specific conflicts before their broader validation errors.
DOMAIN_ERRORS = (
    (VehicleNumberInUse, "vehicle_number_in_use", 409),
    (CategoryInUse, "category_in_use", 409),
    (SimilarCategory, "similar_category", 409),
    (CategoryConflict, "category_conflict", 409),
    (AttachmentNameConflict, "attachment_name_conflict", 409),
    (AttachmentNameError, "invalid_attachment_name", 400),
    (ImageDimensionsTooLarge, "image_dimensions_too_large", 400),
    (AttachmentTooLarge, "file_too_large", 413),
)


def error(
    code,
    message,
    status,
):
    return JSONResponse(
        {"error": {"code": code, "message": message}},
        status_code=status,
    )


def configure_http(
    app,
    settings,
):
    _register_security_headers(
        app,
        settings,
    )
    _register_domain_errors(app)
    _register_storage_errors(app)
    _register_request_errors(app)


def _register_security_headers(
    app,
    settings,
):
    @app.middleware("http")
    async def security_headers(
        request,
        call_next,
    ):
        try:
            length = int(
                request.headers.get(
                    "content-length",
                    "0",
                )
            )
        except ValueError:
            return error(
                "validation_error",
                "Invalid content length.",
                400,
            )
        if length > MAX_ATTACHMENT_BYTES + 65536:
            return error(
                "file_too_large",
                "The file must be 25 MB or smaller.",
                413,
            )
        if (
            settings.production
            and request.url.scheme != "https"
        ):
            return RedirectResponse(
                str(request.url.replace(scheme="https")),
                status_code=307,
            )
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers.setdefault(
            "X-Frame-Options",
            "DENY",
        )
        response.headers["Referrer-Policy"] = "same-origin"
        if not request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "private, no-store"
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
            + ("; img-src 'self' blob:" if request.url.path == "/" else ""),
        )
        return response


def _register_domain_errors(app):
    @app.exception_handler(AuthenticationRequired)
    async def authentication_error(
        request,
        exc,
    ):
        return (
            error(
                "authentication_required",
                "Sign in to continue.",
                401,
            )
            if request.url.path.startswith("/api/")
            else RedirectResponse(
                "/login/",
                303,
            )
        )

    @app.exception_handler(AccessDenied)
    async def denied(
        request,
        exc,
    ):
        return error(
            "forbidden",
            str(exc),
            403,
        )

    @app.exception_handler(DomainError)
    async def domain_error(
        request,
        exc,
    ):
        for exception_type, code, status in DOMAIN_ERRORS:
            if isinstance(
                exc,
                exception_type,
            ):
                return error(
                    code,
                    str(exc),
                    status,
                )
        if isinstance(
            exc,
            DriverValidationError,
        ):
            return JSONResponse(
                {
                    "error": {
                        "code": "driver_validation",
                        "message": str(exc),
                        "field": exc.field,
                        "reason": exc.reason,
                    }
                },
                status_code=400,
            )
        return error(
            "validation_error",
            str(exc),
            400,
        )

    @app.exception_handler(NotFound)
    async def missing(
        request,
        exc,
    ):
        return error(
            "not_found",
            "This record could not be found.",
            404,
        )


def _register_storage_errors(app):
    @app.exception_handler(psycopg.Error)
    async def database_error(
        request,
        exc,
    ):
        if (
            isinstance(
                exc,
                psycopg.errors.UniqueViolation,
            )
            and exc.diag.constraint_name == "hspace_vehicle_category_unique"
        ):
            return error(
                "category_in_use",
                "This vehicle already has an attachment in this category, in Photos or Files.",
                409,
            )
        return error(
            "storage_unavailable",
            "Storage is temporarily unavailable.",
            503,
        )

    @app.exception_handler(OSError)
    async def file_error(
        request,
        exc,
    ):
        missing_file = isinstance(
            exc,
            FileNotFoundError,
        )
        return error(
            "not_found" if missing_file else "storage_unavailable",
            "The file is unavailable.",
            404 if missing_file else 503,
        )


def _register_request_errors(app):
    @app.exception_handler(RequestValidationError)
    async def request_error(
        request,
        exc,
    ):
        return error(
            "validation_error",
            "Invalid request parameters.",
            400,
        )

    @app.exception_handler(HTTPException)
    async def http_error(
        request,
        exc,
    ):
        return error(
            "request_failed",
            str(exc.detail),
            exc.status_code,
        )
