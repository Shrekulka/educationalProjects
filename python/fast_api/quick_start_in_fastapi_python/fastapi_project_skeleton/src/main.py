# fastapi_project_skeleton/src/main.py

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from src.config import settings
from src.database import check_db_connection
from src.logger import logger
from src.routers import router as api_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Выполняется один раз при старте приложения — удобное место проверить,
    # что все внешние зависимости (база данных и т.п.) доступны до приёма запросов
    if not await check_db_connection():
        logger.warning("Приложение стартует без подключения к базе данных")
    yield
    # Код после yield выполнился бы при остановке приложения (если понадобится)


def create_app() -> FastAPI:
    """
    Фабрика приложения. Роуты не описаны прямо здесь, а собраны в src/routers —
    main.py только создаёт FastAPI и подключает уже готовый набор роутов.
    """
    app = FastAPI(debug=settings.debug, lifespan=lifespan)
    app.include_router(api_router)
    return app


app = create_app()


if __name__ == "__main__":
    try:
        uvicorn.run(app, host="127.0.0.1", port=8000)
    except KeyboardInterrupt:
        logger.info("Program interrupted by user")
    except Exception as e:
        logger.error(f"Unexpected error occurred: {e}")