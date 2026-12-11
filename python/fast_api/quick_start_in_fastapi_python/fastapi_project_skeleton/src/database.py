# fastapi_project_skeleton/src/database.py

"""
Асинхронное подключение к базе данных на SQLAlchemy 2.0.

Что здесь есть:
  - engine — асинхронный движок, одно подключение к БД на всё приложение;
  - async_session_factory — фабрика сессий для одного запроса/операции;
  - Base — базовый класс, от которого наследуются все модели таблиц;
  - get_db — зависимость FastAPI, отдаёт сессию и сама закрывает её после запроса;
  - check_db_connection — проверка, что база вообще доступна (для health-check).
"""

from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from src.config import settings
from src.logger import logger

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,     # в консоль печатается каждый SQL-запрос — удобно при отладке
    pool_pre_ping=True,      # проверять соединение перед использованием (не ловить "битые" коннекты)
)

async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # объекты остаются доступны для чтения после commit()
)


class Base(DeclarativeBase):
    """Базовый класс для моделей. Конкретные таблицы наследуются от него."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Отдаёт одну сессию на время обработки запроса.

    Используется через Depends в роутах: если внутри запроса всё прошло без
    ошибок — изменения сохраняются (commit), если было исключение — откатываются
    (rollback), сессия в любом случае закрывается по завершении.
    """
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# Готовый тип для роутов: def route(db: DbSession) -> ... вместо
# def route(db: AsyncSession = Depends(get_db)) -> ... в каждом файле
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def check_db_connection() -> bool:
    """Простая проверка, что база данных отвечает — для health-check эндпоинта."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.error("Не удалось подключиться к базе данных: {}", exc)
        return False