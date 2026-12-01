"""Application error types and FastAPI exception handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger

logger = get_logger(__name__)


class QorvexError(Exception):
    """Base class for errors that map to a deterministic API response."""

    status_code = 400
    code = "qorvex_error"

    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_payload(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class SequenceInputError(QorvexError):
    status_code = 422
    code = "sequence_input_error"


class InvalidSequenceError(QorvexError):
    status_code = 422
    code = "invalid_sequence"


class NotFoundError(QorvexError):
    status_code = 404
    code = "not_found"


class ArtifactMissingError(QorvexError):
    status_code = 503
    code = "artifact_missing"


class ExternalServiceError(QorvexError):
    status_code = 502
    code = "external_service_error"


class AnalysisError(QorvexError):
    status_code = 500
    code = "analysis_error"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(QorvexError)
    async def handle_qorvex_error(_: Request, exc: QorvexError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_payload())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "request_validation_error",
                    "message": "The request payload failed validation.",
                    "details": {"errors": exc.errors()},
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "An unexpected internal error occurred.",
                    "details": {},
                }
            },
        )
