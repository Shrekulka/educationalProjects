# fastapi_project_skeleton/src/routers/__init__.py

"""
Собирает роуты всех модулей в один router, который main.py подключает
к приложению одной строкой. Новый модуль с роутами — это ещё один файл
здесь и ещё один router.include_router(...) ниже.
"""

from fastapi import APIRouter

from src.routers.posts_router import router as examples_router
from src.routers.system import router as system_router

router = APIRouter()
router.include_router(system_router)
router.include_router(examples_router)