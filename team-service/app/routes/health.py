from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from app.routes.dependencies import get_db_readiness_checker

router = APIRouter(tags=["Health"])


@router.get("/health/live")
def liveness() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/health/ready")
def readiness(
    check_db: Annotated[Callable[[], bool], Depends(get_db_readiness_checker)],
) -> JSONResponse:
    if not check_db():
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not_ready",
                "error": {
                    "code": "DATABASE_UNAVAILABLE",
                    "message": "Banco de dados indisponível.",
                },
            },
        )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"status": "ready"},
    )
