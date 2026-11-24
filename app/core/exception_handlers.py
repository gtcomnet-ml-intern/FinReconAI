import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import FinReconException

logger = logging.getLogger(__name__)

async def finrecon_exception_handler(
    request: Request,
    exc: FinReconException,
) -> JSONResponse:
    logger.warning(
        "Application exception: %s %s - %s",
        request.method,
        request.url.path,
        exc.message,
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.message,
        },
    )


async def unexpected_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    logger.exception(
        "Unexpected expected on %s %s",
        request.method,
        request.url.path,
    )

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": "An unexpected error occurred."
        },
    )
def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(
        FinReconException,
        finrecon_exception_handler,
    )

    app.add_exception_handler(
        Exception,
        unexpected_exception_handler,
    )