# fastapi_project_skeleton/src/routers/schemas.py

"""
Pydantic-схемы домена posts — то, что реально приходит от клиента и уходит клиенту.
Отдельно от models.py: модель БД может содержать поля, которые не должны попадать
в ответ API (пароли, внутренние флаги), либо наоборот — поля, которых в БД нет.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PostCreate(BaseModel):
    """Что клиент присылает при создании поста."""

    title: str


class PostRead(BaseModel):
    """Что API отдаёт клиенту."""

    model_config = ConfigDict(from_attributes=True)  # разрешает строить схему из объекта SQLAlchemy напрямую

    id: int
    title: str
    created_at: datetime