# llm_langchain_portfolio/10_chainlit_prototype/app.py

"""
app.py
--------
Прототип чат-интерфейса поддержки интернет-магазина «Техносклад» на
Chainlit — фронтенд к той же RAG-системе по PDF-регламенту, что и в
проектах 07 и 09, только теперь с полноценным пользовательским
интерфейсом вместо консоли.

В отличие от 01–09, здесь нет пары raw/framework: материал курса для
Chainlit сознательно не разбирает HTML/CSS/JS, то есть у самого урока
нет ручной альтернативы — весь смысл фреймворка как раз в том, чтобы не
писать фронтенд самостоятельно. Собственный минимальный HTTP+веб-сервер
для контраста был бы кодом ради симметрии с другими проектами, а не ради
понимания — поэтому здесь один файл, framework-only.

Что показывает этот файл (всё — из одного урока курса, ничего не выдумано):
    - @cl.set_chat_profiles + cl.Starter — стартовый экран с подсказками
    - cl.ChatSettings (Select/Slider) — пользователь регулирует top_k и
      температуру не переписывая код
    - потоковая генерация через msg.stream_token() и async/await —
      чтобы одновременно отвечать нескольким пользователям, а не
      блокировать сервер на время ожидания ответа от Ollama
    - cl.Text-элементы — показываем, на каких фрагментах регламента
      основан ответ (тот самый принцип "Process interaction" из урока:
      доверие пользователя растёт, когда видно источник ответа)
    - cl.Action + @cl.action_callback — кнопка эскалации к живому
      оператору, если RAG не смог ответить по регламенту
    - @cl.password_auth_callback — простой вход по логин/паролю
    - @cl.data_layer (data_layer.py) — сохранение истории чатов и
      фидбека между перезапусками сессии

Запуск:
    pip install chainlit langchain-community langchain-text-splitters
    pip install langchain-ollama langchain-core pypdf
    ollama pull llama3.2:latest
    ollama pull nomic-embed-text

    chainlit create-secret        # один раз, добавить вывод в .env как CHAINLIT_AUTH_SECRET
    chainlit run 10_chainlit_prototype/app.py -w
"""

from pathlib import Path
from typing import Optional

import chainlit as cl
from chainlit.input_widget import Select, Slider
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter

from data_layer import InMemoryDataLayer


CHAT_MODEL = "llama3.2:latest"
EMBED_MODEL = "nomic-embed-text"
CHUNK_SIZE = 600
CHUNK_OVERLAP = 150
DEFAULT_TOP_K = 3
DEFAULT_TEMPERATURE = 0.0

PDF_PATH = Path(__file__).resolve().parent / "shop_policy.pdf"

SYSTEM_PROMPT = (
    "Ты — ассистент службы поддержки интернет-магазина «Техносклад». "
    "Отвечай на вопрос покупателя, используя ТОЛЬКО приведённый фрагмент "
    "регламента. Если ответа в нём нет, честно скажи, что не знаешь, и "
    "предложи передать вопрос оператору. Отвечай кратко.\nРегламент: {context}"
)


class PrefixedOllamaEmbeddings(Embeddings):
    """
    Обёртка над OllamaEmbeddings, добавляющая префиксы nomic-embed-text.

    Та же обёртка, что и в проектах 07 и 09: модель ожидает
    search_document: для документов и search_query: для запросов, сама
    OllamaEmbeddings их не подставляет.
    """

    def __init__(self, embeddings: OllamaEmbeddings) -> None:
        """Оборачивает уже созданный OllamaEmbeddings — сам ничего не подключает."""
        self._embeddings = embeddings

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Векторизует чанки базы знаний с префиксом search_document:."""
        return self._embeddings.embed_documents([f"search_document: {text}" for text in texts])

    def embed_query(self, text: str) -> list[float]:
        """Векторизует вопрос пользователя с префиксом search_query:."""
        return self._embeddings.embed_query(f"search_query: {text}")


def load_knowledge_base(path: Path = PDF_PATH) -> InMemoryVectorStore:
    """
    Загружает PDF-регламент, режет на чанки и строит векторное хранилище.

    Вызывается ОДИН РАЗ на весь процесс, при импорте модуля — база
    знаний общая для всех пользователей и не меняется между сессиями,
    в отличие от настроек чата (temperature, top_k), которые у каждого
    пользователя свои и хранятся в cl.user_session.

    :param path: путь до PDF-регламента.
    :return: готовое к поиску векторное хранилище.
    """
    pages = PyPDFLoader(str(path)).load()
    full_text = "\n".join(page.page_content for page in pages)
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks = [
        Document(page_content=chunk, metadata={"source": path.name})
        for chunk in splitter.split_text(full_text)
    ]
    embeddings = PrefixedOllamaEmbeddings(OllamaEmbeddings(model=EMBED_MODEL))
    return InMemoryVectorStore.from_documents(chunks, embedding=embeddings)


VECTORSTORE = load_knowledge_base()
PROMPT = ChatPromptTemplate.from_messages([("system", SYSTEM_PROMPT), ("human", "{question}")])


# --- Аутентификация -----------------------------------------------------

# Для простоты — как и в уроке — учётные записи прямо в коде. В реальном
# приложении это таблица пользователей в базе данных, а пароли хранятся
# в хешированном виде.
DEMO_USERS = [
    cl.User(identifier="admin", metadata={"username": "admin", "password": "admin", "role": "admin"}),
    cl.User(identifier="operator", display_name="Оператор поддержки", metadata={"username": "operator", "password": "support", "role": "operator"}),
]


@cl.password_auth_callback
async def authenticate(username: str, password: str) -> Optional[cl.User]:
    """
    Проверяет пару логин/пароль по демо-списку пользователей.

    Начиная с недавних версий Chainlit колбэк должен быть асинхронным
    (возвращать Awaitable) — в уроке курса функция синхронная, это
    единственное отличие от показанного там кода.

    :param username: введённый логин.
    :param password: введённый пароль.
    :return: найденный пользователь или None, если пара не подошла.
    """
    for user in DEMO_USERS:
        if user.metadata["username"] == username and user.metadata["password"] == password:
            return user
    return None


@cl.data_layer
def get_data_layer() -> InMemoryDataLayer:
    """Регистрирует собственный Data Layer — вызывается Chainlit один раз при старте."""
    return InMemoryDataLayer()


# --- Стартовый экран -----------------------------------------------------


@cl.set_chat_profiles
async def chat_profiles(current_user: cl.User) -> list[cl.ChatProfile]:
    """Профиль приложения с иконкой, описанием и стартовыми подсказками."""
    return [
        cl.ChatProfile(
            name="Поддержка «Техносклад»",
            markdown_description="Ассистент по регламенту магазина: доставка, возврат, гарантия.",
            starters=[
                cl.Starter(label="Возврат товара", message="Сколько дней есть на возврат товара?"),
                cl.Starter(label="Гарантия на технику", message="Какая гарантия на стиральную машину?"),
                cl.Starter(label="Служба поддержки", message="Во сколько работает служба поддержки?"),
                cl.Starter(label="Бесплатная доставка", message="От какой суммы доставка бесплатная?"),
            ],
        )
    ]


@cl.on_chat_start
async def on_chat_start() -> None:
    """
    Отправляет форму настроек чата и приветствие с именем вошедшего
    пользователя. Значения по умолчанию дублируются в cl.user_session
    сразу здесь — @cl.on_settings_update сработает только после того,
    как пользователь сам откроет и подтвердит форму настроек, а до
    этого момента сообщения обрабатывать нужно уже сейчас.
    """
    await cl.ChatSettings(
        [
            Select(
                id="top_k",
                label="Сколько фрагментов регламента подмешивать",
                values=["1", "3", "5"],
                initial_index=1,
            ),
            Slider(
                id="temperature",
                label="Температура модели",
                initial=DEFAULT_TEMPERATURE,
                min=0,
                max=1,
                step=0.1,
            ),
        ]
    ).send()
    cl.user_session.set("top_k", DEFAULT_TOP_K)
    cl.user_session.set("temperature", DEFAULT_TEMPERATURE)

    current_user = cl.user_session.get("user")
    await cl.Message(
        content=f"Добро пожаловать, {current_user.display_name or current_user.identifier}! "
        "Спрашивайте о доставке, возврате или гарантии."
    ).send()


@cl.on_settings_update
async def on_settings_update(settings: dict) -> None:
    """Сохраняет выбранные пользователем top_k и температуру в его сессии."""
    cl.user_session.set("top_k", int(settings["top_k"]))
    cl.user_session.set("temperature", settings["temperature"])


# --- Основной цикл ---------------------------------------------------------


@cl.on_message
async def on_message(message: cl.Message) -> None:
    """
    Обрабатывает вопрос пользователя: находит фрагменты регламента,
    стримит ответ модели и прикладывает найденные фрагменты как
    элементы сообщения вместе с кнопкой эскалации к оператору.

    Настройки (top_k, temperature) читаются из cl.user_session на
    КАЖДОЕ сообщение, а не один раз при старте чата — иначе смена
    настроек через форму не подействовала бы на уже открытый чат.
    """
    top_k = cl.user_session.get("top_k", DEFAULT_TOP_K)
    temperature = cl.user_session.get("temperature", DEFAULT_TEMPERATURE)

    found_docs = await VECTORSTORE.asimilarity_search(message.content, k=top_k)
    context = "\n\n".join(doc.page_content for doc in found_docs)

    text_elements = [
        cl.Text(content=doc.page_content, name=f"Фрагмент регламента {index + 1}", display="side")
        for index, doc in enumerate(found_docs)
    ]
    escalate_action = cl.Action(
        name="escalate_to_operator",
        label="🧑‍💼 Передать оператору",
        payload={"question": message.content},
        tooltip="Если ответ не помог — передать вопрос живому оператору",
    )

    llm = ChatOllama(model=CHAT_MODEL, temperature=temperature)
    prompt_messages = PROMPT.invoke({"question": message.content, "context": context}).to_messages()

    answer_message = cl.Message(content="", elements=text_elements, actions=[escalate_action])
    # Потоковая генерация через astream — асинхронный вариант stream,
    # который не блокирует сервер на время ожидания токенов от Ollama и
    # позволяет обрабатывать сообщения нескольких пользователей
    # одновременно, а не по очереди.
    async for chunk in llm.astream(prompt_messages):
        await answer_message.stream_token(chunk.content)
    await answer_message.send()


@cl.action_callback("escalate_to_operator")
async def on_escalate(action: cl.Action) -> None:
    """
    Обрабатывает нажатие кнопки эскалации: в реальном приложении здесь
    была бы постановка тикета в очередь поддержки — для прототипа
    достаточно подтверждающего сообщения пользователю.
    """
    await action.remove()
    await cl.Message(
        content="Вопрос передан оператору поддержки, он подключится в ближайшее время."
    ).send()
