from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    ApplicationError,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)

STATUS_CODES = {
    NotFoundError: 404,
    ForbiddenError: 403,
    ConflictError: 409,
    BadRequestError: 400,
    ValidationError: 422,
}


async def application_exception_handler(
    request: Request,
    exc: ApplicationError,
) -> JSONResponse:
    status_code = STATUS_CODES.get(type(exc), 500)

    return JSONResponse(
        status_code=status_code,
        content={"detail": str(exc)},
    )
