"""Spec 0 §3.5 — RFC 9457 problem+json errors."""
import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

log = structlog.get_logger()


class AppError(Exception):
    status = 400
    code = "app.error"
    title = "Something went wrong"

    def __init__(self, detail: str = "", **extra):
        super().__init__(detail or self.title)
        self.detail, self.extra = detail, extra


class NotFound(AppError):
    status, code, title = 404, "app.not_found", "Not found"


class Forbidden(AppError):
    status, code, title = 403, "auth.forbidden", "Not allowed"


class Unauthorized(AppError):
    status, code, title = 401, "auth.unauthorized", "Please sign in"


class InvalidCredentials(AppError):
    status, code, title = 401, "auth.invalid_credentials", "Wrong email or password"


class TooManyAttempts(AppError):
    status, code, title = 429, "auth.too_many_attempts", "Too many wrong passwords. Try again in 15 minutes"


class InvalidInput(AppError):
    status, code, title = 422, "app.invalid_input", "Check the highlighted fields"


class DomainError(AppError):
    status, code, title = 409, "domain.conflict", "This action isn't possible right now"


class TooLarge(AppError):
    status, code, title = 413, "doc.too_large", "File is too large"


class ProviderError(AppError):
    status, code, title = 502, "provider.failed", "An AI service didn't respond"


class BudgetExceeded(AppError):
    status, code, title = 429, "ai.budget_exceeded", "Daily AI budget reached"


class RepoNotFound(AppError):
    status, code, title = 404, "repo.not_found", "Repo not found or private"


class RepoRateLimited(AppError):
    status, code, title = 429, "repo.rate_limited", "GitHub is busy, try again in a few minutes"


class Unavailable(AppError):
    status, code, title = 503, "app.unavailable", "This feature isn't available on this server"


def _problem(request: Request, status: int, code: str, title: str, detail: str = "", **extra) -> JSONResponse:
    body = {"type": "about:blank", "title": title, "status": status, "detail": detail, "code": code,
            "request_id": getattr(request.state, "request_id", None), **extra}
    return JSONResponse(body, status_code=status, media_type="application/problem+json")


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        return _problem(request, exc.status, exc.code, exc.title, exc.detail, **exc.extra)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        errors = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
        return _problem(request, 422, "app.invalid_input", "Check the highlighted fields", errors=errors)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("unhandled", error=str(exc))
        return _problem(request, 500, "app.internal", "Unexpected error — try again")
