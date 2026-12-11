# fastapi_project_skeleton/src/models.py

"""
Пример модели — шаблон для своих таблиц. Можно удалить и завести реальные
модели по такому же образцу (или разложить по модулям, когда таблиц станет много).
"""

from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class Example(Base):
    __tablename__ = "examples"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())