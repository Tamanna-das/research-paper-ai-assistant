"""Expected, user-facing errors.

Each error carries the HTTP status code it should map to. The FastAPI
exception handler in `main.py` converts them into JSON responses, so
service code can raise clean domain errors instead of leaking
implementation details.
"""
from __future__ import annotations


class AppError(Exception):
    """Base class for expected application errors."""

    status_code = 400

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationError(AppError):
    """The request is well-formed but semantically invalid."""

    status_code = 400


class NotFoundError(AppError):
    status_code = 404


class FileTooLargeError(AppError):
    status_code = 413


class PDFParseError(AppError):
    """The file could not be parsed as a (usable) PDF."""

    status_code = 422


class NoTextExtractedError(AppError):
    """The PDF parsed fine but contained no extractable text (e.g. scanned)."""

    status_code = 422


class MissingApiKeyError(AppError):
    """OpenAI (or other) API key is not configured."""

    status_code = 503


class UpstreamServiceError(AppError):
    """A call to the embedding/LLM API failed (network, rate limit, bad key...)."""

    status_code = 502
