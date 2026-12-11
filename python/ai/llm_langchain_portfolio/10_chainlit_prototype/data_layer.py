# llm_langchain_portfolio/10_chainlit_prototype/data_layer.py

"""
data_layer.py
---------------
Собственный Data Layer для Chainlit поверх обычных Python-словарей в
памяти процесса — тот же принцип, что и MemorySaver в проекте 03: без
внешней БД, чтобы просто запустить и увидеть, как работает механизм.
Chainlit из коробки поддерживает готовую интеграцию с PostgreSQL и это
рекомендуемый вариант для реального приложения — здесь вместо неё
самодельная реализация, специально ради того, чтобы увидеть, из чего
Data Layer вообще состоит.

Sущности, которые он обслуживает:
    User      — учётная запись (та же, что возвращает password_auth_callback)
    Thread    — конкретный чат пользователя (появляется в боковой панели)
    Step      — один шаг генерации: сообщение пользователя, ответ модели
    Element   — вложение к шагу (здесь — фрагменты регламента, cl.Text)
    Feedback  — лайк/дизлайк под ответом ассистента

BaseDataLayer — абстрактный класс: любая его реализация обязана
реализовать ВСЕ абстрактные методы, иначе класс невозможно
инстанцировать. В их число входит close() — метод, вызываемый при
остановке Chainlit-сервера для аккуратного освобождения ресурсов
(соединений с БД и т.п.); здесь ресурсов, кроме памяти процесса, нет,
поэтому реализация — просто очистка словарей. Также в их число входит
get_favorite_steps() — избранные шаги пользователя, отдельная функция
Chainlit, не пересекающаяся с Feedback; для этого прототипа она не
нужна, реализация — пустой список.

ВАЖНО: это исключительно учебная реализация. Данные живут только в
памяти процесса — перезапуск приложения стирает всё. Для настоящего
продакшена — PostgreSQL-интеграция из коробки или собственный Data
Layer поверх реальной БД, а не списков и словарей Python.
"""

import json
from datetime import datetime
from typing import Optional

from chainlit.data.base import BaseDataLayer
from chainlit.element import Element, ElementDict
from chainlit.step import StepDict
from chainlit.types import (
    Feedback,
    PageInfo,
    PaginatedResponse,
    Pagination,
    ThreadDict,
    ThreadFilter,
)
from chainlit.user import PersistedUser, User


class InMemoryDataLayer(BaseDataLayer):
    """
    Data Layer на словарях в памяти процесса.

    Один экземпляр создаётся один раз за всё время жизни приложения
    (Chainlit вызывает фабрику из @cl.data_layer один раз при старте),
    поэтому все пользователи процесса делят один и тот же набор
    словарей — ровно как один MemorySaver в проекте 03 обслуживает все
    thread_id сразу.
    """

    def __init__(self) -> None:
        """Создаёт пустые хранилища — по одному словарю на каждую сущность."""
        self.users: dict[str, PersistedUser] = {}
        self.threads: dict[str, ThreadDict] = {}
        self.elements: dict[str, ElementDict] = {}
        self.steps: dict[str, StepDict] = {}
        self.feedback: dict[str, Feedback] = {}

    async def close(self) -> None:
        """Освобождает ресурсы при остановке сервера — здесь просто очищает словари."""
        self.users.clear()
        self.threads.clear()
        self.elements.clear()
        self.steps.clear()
        self.feedback.clear()

    async def build_debug_url(self) -> str:
        """Ссылка на внешний дебаг-инструмент (например, LangSmith) — здесь не используется."""
        return ""

    # --- Users ---------------------------------------------------------

    async def get_user(self, identifier: str) -> Optional[PersistedUser]:
        """Возвращает сохранённого пользователя по идентификатору или None."""
        return self.users.get(identifier)

    async def create_user(self, user: User) -> Optional[PersistedUser]:
        """
        Превращает User (то, что вернул password_auth_callback) в
        PersistedUser — с добавленными id и датой создания — и
        сохраняет. Вызывается автоматически после каждого успешного
        входа: create_user идемпотентна и перезаписывает запись, если
        пользователь уже существовал.
        """
        persisted_user = PersistedUser(
            id=user.identifier,
            createdAt=datetime.now().isoformat(),
            identifier=user.identifier,
            display_name=user.display_name,
            metadata=user.metadata,
        )
        self.users[user.identifier] = persisted_user
        return persisted_user

    # --- Feedback --------------------------------------------------------

    async def upsert_feedback(self, feedback: Feedback) -> str:
        """Создаёт или обновляет отметку 👍/👎 под сообщением ассистента."""
        feedback_id = feedback.id or str(len(self.feedback) + 1)
        feedback.id = feedback_id
        self.feedback[feedback_id] = feedback
        return feedback_id

    async def delete_feedback(self, feedback_id: str) -> bool:
        """Удаляет отметку по идентификатору, возвращает True, если она существовала."""
        if feedback_id in self.feedback:
            del self.feedback[feedback_id]
            return True
        return False

    # --- Elements ----------------------------------------------------

    async def create_element(self, element: Element) -> None:
        """
        Сохраняет вложение к шагу — например, cl.Text с фрагментом
        регламента, который RAG-цепочка приложила к ответу.

        element.to_dict() — метод самого Chainlit, превращающий объект
        Element обратно в plain-словарь ElementDict, в том же формате,
        в котором остальные методы этого класса ожидают элементы.
        """
        element_dict = element.to_dict()
        self.elements[element_dict["id"]] = element_dict

    async def get_element(self, thread_id: str, element_id: str) -> Optional[ElementDict]:
        """Возвращает сохранённый элемент по его идентификатору."""
        return self.elements.get(element_id)

    async def delete_element(self, element_id: str, thread_id: Optional[str] = None) -> None:
        """Удаляет элемент, если он существует."""
        self.elements.pop(element_id, None)

    # --- Steps ---------------------------------------------------------

    async def create_step(self, step_dict: StepDict) -> None:
        """Сохраняет новый шаг диалога (вопрос пользователя или ответ модели)."""
        self.steps[step_dict["id"]] = step_dict

    async def update_step(self, step_dict: StepDict) -> None:
        """
        Обновляет существующий шаг — вызывается многократно во время
        потоковой генерации ответа, по мере поступления новых токенов.
        """
        self.steps[step_dict["id"]] = step_dict

    async def delete_step(self, step_id: str) -> None:
        """Удаляет шаг, если он существует."""
        self.steps.pop(step_id, None)

    async def get_favorite_steps(self, user_id: str) -> list[StepDict]:
        """Избранные пользователем шаги — в этом прототипе функциональность не задействована."""
        return []

    # --- Threads ---------------------------------------------------------

    async def get_thread_author(self, thread_id: str) -> str:
        """Возвращает идентификатор владельца чата — нужно Chainlit для проверки прав доступа."""
        thread = self.threads.get(thread_id)
        return thread["userId"] if thread else "Unknown"

    async def delete_thread(self, thread_id: str) -> None:
        """Удаляет чат, если он существует."""
        self.threads.pop(thread_id, None)

    async def list_threads(
        self, pagination: Pagination, filters: ThreadFilter
    ) -> PaginatedResponse[ThreadDict]:
        """
        Возвращает чаты одного пользователя постранично — этим списком
        заполняется боковая панель с историей чатов.

        :param pagination: сколько чатов вернуть (first) и с какого
            места продолжить (cursor — id последнего чата с прошлой
            страницы).
        :param filters: обязателен userId — чужие чаты не отдаются.
        :raises ValueError: если userId не передан.
        """
        if not filters.userId:
            raise ValueError("userId is required")

        threads = [t for t in self.threads.values() if t["userId"] == filters.userId]
        threads.sort(key=lambda t: t["createdAt"], reverse=True)

        start = 0
        if pagination.cursor:
            for index, thread in enumerate(threads):
                if thread["id"] == pagination.cursor:
                    start = index + 1
                    break
        end = start + pagination.first
        page = threads[start:end]

        return PaginatedResponse(
            pageInfo=PageInfo(
                hasNextPage=len(threads) > end,
                startCursor=page[0]["id"] if page else None,
                endCursor=page[-1]["id"] if page else None,
            ),
            data=page,
        )

    async def get_thread(self, thread_id: str) -> Optional[ThreadDict]:
        """Возвращает чат вместе со всеми его шагами и элементами — для открытия старого чата из истории."""
        thread = self.threads.get(thread_id)
        if thread is None:
            return None
        thread["steps"] = [s for s in self.steps.values() if s["threadId"] == thread_id]
        thread["elements"] = [e for e in self.elements.values() if e.get("threadId") == thread_id]
        return thread

    async def update_thread(
        self,
        thread_id: str,
        name: Optional[str] = None,
        user_id: Optional[str] = None,
        metadata: Optional[dict] = None,
        tags: Optional[list[str]] = None,
    ) -> None:
        """
        Создаёт чат при первом сообщении или обновляет его поля при
        последующих — Chainlit вызывает этот метод и для создания, и
        для переименования чата, поэтому оба случая обрабатываются
        одной функцией: если чата ещё нет — создать, если есть —
        обновить только переданные поля.
        """
        existing = self.threads.get(thread_id)
        if existing is not None:
            if name is not None:
                existing["name"] = name
            if user_id is not None:
                existing["userId"] = user_id
                existing["userIdentifier"] = user_id
            if metadata is not None:
                existing["metadata"] = json.dumps(metadata)
            if tags is not None:
                existing["tags"] = tags
            return

        self.threads[thread_id] = ThreadDict(
            id=thread_id,
            createdAt=datetime.now().isoformat(),
            name=name,
            userId=user_id,
            userIdentifier=user_id,
            tags=tags,
            metadata=json.dumps(metadata) if metadata else None,
            steps=[],
            elements=None,
        )
