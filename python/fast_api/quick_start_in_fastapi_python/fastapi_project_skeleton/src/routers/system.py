# fastapi_project_skeleton/src/routers/system.py

"""Служебные роуты: корень приложения и health-check."""

from fastapi import APIRouter
from sqlalchemy import select

from src.config import settings
from src.database import DbSession
from src.logger import logger

router = APIRouter(tags=["system"])


@router.get("/")
def read_root():
    logger.info("Handling request to root endpoint")
    return {"message": "Hello, World!"}


@router.get("/health")
async def health_check(db: DbSession):
    db_ok = True
    try:
        await db.execute(select(1))
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "debug": settings.debug, "database": db_ok}