# fastapi_project_skeleton/src/logger.py
"""
Настройка логирования на loguru: цветной вывод в консоль, опциональная запись
в файл с ежедневной ротацией, и перехват логов сторонних библиотек (uvicorn,
httpx и т.п.), чтобы все логи в проекте выглядели одинаково.
"""

import inspect
import logging
import sys
from pathlib import Path

from loguru import logger

from src.config import settings

LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"
LOGS_DIR.mkdir(exist_ok=True)

# Убираем дефолтный обработчик loguru, дальше настраиваем свои с нуля
logger.remove()

# Свой цвет на каждый уровень логирования — для WARNING/ERROR/CRITICAL добавлен
# ещё и цветной фон, чтобы такие сообщения было видно сразу, не вчитываясь
logger.level("DEBUG", color="<dim><cyan>")
logger.level("INFO", color="<bold><white>")
logger.level("SUCCESS", color="<bold><green>")
logger.level("WARNING", color="<bold><black><YELLOW>")
logger.level("ERROR", color="<bold><white><RED>")
logger.level("CRITICAL", color="<bold><white><MAGENTA>")

CONSOLE_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
    "<level>{message}</level>"
)

# Вывод в консоль: в debug-режиме видно всё вплоть до DEBUG, иначе только INFO и выше
logger.add(
    sys.stdout,
    level="DEBUG" if settings.debug else "INFO",
    colorize=True,
    format=CONSOLE_FORMAT,
    backtrace=True,
    diagnose=settings.debug,  # показывать значения переменных в трейсбэке — только не в проде
)

# Запись в файл включается отдельно через .env (LOG_TO_FILE=True)
if settings.log_to_file:
    logger.add(
        LOGS_DIR / "app_{time:YYYY-MM-DD}.log",
        level="DEBUG",
        rotation="00:00",        # новый файл каждую полночь
        retention="14 days",     # старые файлы старше 14 дней удаляются автоматически
        compression="zip",       # ротированные файлы архивируются
        encoding="utf-8",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        backtrace=True,
        diagnose=False,  # в файл — без значений переменных, там могут быть секреты
    )


class InterceptHandler(logging.Handler):
    """
    Перехватывает сообщения стандартного logging (их отправляют uvicorn, httpx,
    sqlalchemy и другие библиотеки) и передаёт их в loguru, чтобы все логи в
    проекте — и ваши, и библиотечные — шли через один и тот же формат и файл.
    """

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        # Поднимаемся по стеку вызовов до места в коде библиотеки, откуда пришёл
        # лог, чтобы в консоли был виден реальный источник, а не этот перехватчик
        frame, depth = inspect.currentframe(), 0
        while frame and (depth == 0 or frame.f_code.co_filename == logging.__file__):
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


# Весь стандартный logging (включая логи uvicorn/FastAPI) теперь идёт через loguru
logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)

# Точечно снижаем уровень для самых "болтливых" библиотек, чтобы не засорять вывод
_NOISY_LOGGERS = ("uvicorn.access", "httpx", "httpcore")
for _name in _NOISY_LOGGERS:
    logging.getLogger(_name).setLevel(logging.WARNING)

logger.info("Логирование настроено (debug={}, log_to_file={})", settings.debug, settings.log_to_file)

__all__ = ["logger"]