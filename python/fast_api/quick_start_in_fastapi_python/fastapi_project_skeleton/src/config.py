# fastapi_project_skeleton/src/config.py

"""
Централизованная конфигурация проекта.

БД задаётся раздельными полями (как в Django и как ждёт официальный docker-образ
postgres: POSTGRES_DB / POSTGRES_USER / POSTGRES_PASSWORD) — это позволяет не дублировать
значения между .env приложения и .env docker-compose для контейнера с базой.

При этом SQLAlchemy (и большинство Python-драйверов БД) хотят не отдельные поля,
а готовую строку подключения — поэтому она не хранится отдельно, а считается один раз
из тех же полей через свойство database_url.
"""

from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # не падать, если в .env есть лишние переменные
    )

    # --- база данных: раздельные поля, имена как у официального образа postgres ---
    # postgresql+asyncpg — асинхронный драйвер, нужен для работы с async SQLAlchemy
    db_engine: str = "postgresql+asyncpg"
    postgres_db: str
    postgres_user: str
    postgres_password: str
    db_host: str = "localhost"
    db_port: int = 5432

    # --- безопасность ---
    secret_key: str

    # --- режим работы ---
    debug: bool = False

    # --- логирование ---
    log_to_file: bool = False

    @property
    def database_url(self) -> str:
        """
        Собирает строку подключения для SQLAlchemy из раздельных полей.

        quote_plus() экранирует спецсимволы в логине/пароле (например "@" или "/"
        внутри пароля) — при ручной склейке f-строкой такие символы тихо ломают
        разбор адреса, а quote_plus() эту проблему снимает.
        """
        user = quote_plus(self.postgres_user)
        password = quote_plus(self.postgres_password)
        return f"{self.db_engine}://{user}:{password}@{self.db_host}:{self.db_port}/{self.postgres_db}"


# Загружается один раз при импорте модуля и переиспользуется везде.
settings = Settings()