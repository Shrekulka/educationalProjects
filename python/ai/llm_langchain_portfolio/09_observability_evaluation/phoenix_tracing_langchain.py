"""
phoenix_tracing_langchain.py
-------------------------------
Та же задача, что и в manual_tracing_raw.py, но трейсинг обеспечивает
Arize Phoenix, а пайплайн собран на LangChain.

Ключевое отличие от raw-версии: инструментирование здесь ВНЕШНЕЕ. Две
строки — register() и LangChainInstrumentor().instrument() — включают
перехват всех компонентов LangChain сразу, после чего сам код пайплайна
пишется так, будто никакого трейсинга нет. В raw-версии каждый шаг
приходилось вручную оборачивать в Span, и добавление нового шага
означало не забыть обернуть и его.

Что Phoenix даёт сверх ручного трейсинга:
1. Веб-интерфейс на http://localhost:6006 вместо чтения JSONL глазами:
   дерево спанов, длительность каждого, вход/выход, токены, ошибки
2. Автоматический подхват вложенности — видно, что retriever вызывался
   внутри цепочки, а не просто список плоских записей
3. Агрегаты по проекту: сколько всего токенов потрачено, медианное время
   ответа — в raw-версии это пришлось бы считать самому

Про версии библиотек: в материале курса используется устаревший
интерфейс (px.Client(endpoint=...), client.upload_dataset(...)).
Актуальный способ — отдельный пакет arize-phoenix-client, см.
phoenix_experiments_langchain.py. Для трейсинга интерфейс не менялся:
phoenix.otel.register() из пакета arize-phoenix-otel работает как и
раньше.

Запуск (нужны ДВА терминала — как в raw-версии MCP из проекта 08):
    pip install arize-phoenix arize-phoenix-otel openinference-instrumentation-langchain
    pip install langchain-community langchain-text-splitters pypdf

    # Терминал 1:
    phoenix serve

    # Терминал 2 (пока первый работает):
    ollama pull llama3.2:latest
    ollama pull nomic-embed-text
    python 09_observability_evaluation/phoenix_tracing_langchain.py

    Затем откройте http://localhost:6006 и выберите проект technosklad-rag.
"""

import warnings
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

# langchain-community целиком выводится из поддержки (проект 07, 08 уже
# упоминали этот процесс на других модулях), и импорт PyPDFLoader из
# него даёт DeprecationWarning при каждом запуске. У самого PyPDFLoader
# при этом нет отдельного пакета-замены — только альтернативы с
# неподходящими для учебного проекта ограничениями (AGPL-лицензия у
# langchain-pymupdf4llm, требование Java в PATH у
# langchain-opendataloader-pdf). Предупреждение подавляется осознанно,
# а не потому что его не заметили.
warnings.filterwarnings(
    "ignore", message=r"`langchain-community` is being sunset", category=DeprecationWarning
)

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableConfig, RunnableLambda, RunnableParallel
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from openinference.instrumentation.langchain import LangChainInstrumentor
from phoenix.otel import register

CHAT_MODEL = "llama3.2:latest"
EMBED_MODEL = "nomic-embed-text"
TOP_K = 3
CHUNK_SIZE = 600
CHUNK_OVERLAP = 150

PROJECT_NAME = "technosklad-rag"
PHOENIX_BASE_URL = "http://localhost:6006"
PHOENIX_ENDPOINT = f"{PHOENIX_BASE_URL}/v1/traces"
PDF_PATH = Path(__file__).resolve().parent / "shop_policy.pdf"

QUESTIONS = [
    "Сколько дней есть на возврат товара и когда вернут деньги?",
    "Какая гарантия на стиральную машину?",
    "Во сколько работает служба поддержки?",
    # Вопрос без ответа в регламенте — полезно посмотреть в Phoenix,
    # какие чанки подтянул retriever, когда подходящих чанков просто нет.
    "Можно ли оплатить заказ криптовалютой?",
]


class PrefixedOllamaEmbeddings(Embeddings):
    """
    Обёртка над OllamaEmbeddings, добавляющая префиксы nomic-embed-text.

    Та же обёртка, что и в проекте 07: модель ожидает search_document:
    для документов и search_query: для запросов, сама OllamaEmbeddings
    их не подставляет. Реализована как полноценный Embeddings, чтобы
    InMemoryVectorStore вызывал её штатно — и чтобы Phoenix увидел
    векторизацию как обычный спан.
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


def ensure_phoenix_running(base_url: str = PHOENIX_BASE_URL) -> None:
    """
    Проверяет, что Phoenix-сервер отвечает, прежде чем отправлять ему трейсы.

    Без этой проверки при незапущенном `phoenix serve` OTel-экспортёр
    несколько раз молча повторяет попытку отправки в фоне (см. сообщения
    "Transient error ... retrying") и не останавливает выполнение —
    скрипт отработает до конца, но ни один трейс так и не попадёт в
    Phoenix, а понять это можно только вчитавшись в лог. Явная проверка
    в начале сразу говорит, что не так и что делать.

    :param base_url: адрес Phoenix, например "http://localhost:6006".
    :raises SystemExit: если сервер не отвечает.
    """
    try:
        urlopen(base_url, timeout=2)
    except (URLError, OSError) as exc:
        raise SystemExit(
            f"Phoenix недоступен на {base_url}. Откройте отдельный терминал, "
            "выполните `phoenix serve` и дождитесь строки "
            "\"Phoenix server running\", затем запустите этот скрипт снова."
        ) from exc


def setup_tracing() -> None:
    """
    Включает трейсинг: регистрирует проект в Phoenix и инструментирует
    LangChain.

    Вызывать ДО создания компонентов цепочки — инструментатор
    перехватывает вызовы классов LangChain, и объекты, созданные раньше,
    в трейс не попадут.
    """
    tracer_provider = register(project_name=PROJECT_NAME, endpoint=PHOENIX_ENDPOINT)
    LangChainInstrumentor().instrument(tracer_provider=tracer_provider)


def load_documents(path: Path = PDF_PATH) -> list[Document]:
    """
    Загружает PDF и режет его на чанки.

    PyPDFLoader отдаёт по одному Document на страницу, поэтому страницы
    сначала склеиваются: иначе факт, попавший на стык страниц,
    разорвался бы по границе Document. RecursiveCharacterTextSplitter
    режет умнее ручной нарезки из raw-версии — сначала пробует по
    абзацам, потом по предложениям и только затем по символам.

    :param path: путь до PDF-регламента.
    :return: список чанков как Document с указанием источника.
    """
    pages = PyPDFLoader(str(path)).load()
    full_text = "\n".join(page.page_content for page in pages)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, add_start_index=True
    )
    chunks = splitter.split_text(full_text)
    return [
        Document(page_content=chunk, metadata={"source": path.name, "chunk": number})
        for number, chunk in enumerate(chunks)
    ]


def build_chain(documents: list[Document]):
    """
    Собирает RAG-цепочку над переданными чанками.

    Метод with_config(run_name=...) задаёт компоненту человекочитаемое
    имя — без него в дереве спанов Phoenix будет безликое RunnableLambda,
    и разбирать трейс станет заметно труднее.

    :param documents: чанки базы знаний.
    :return: кортеж (цепочка, retriever) — retriever возвращается
        отдельно, чтобы при желании посмотреть найденные чанки в коде,
        не только в веб-интерфейсе.
    """
    embeddings = PrefixedOllamaEmbeddings(OllamaEmbeddings(model=EMBED_MODEL))
    vectorstore = InMemoryVectorStore.from_documents(documents, embedding=embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": TOP_K})

    format_documents = RunnableLambda(
        lambda docs: "\n\n".join(doc.page_content for doc in docs)
    ).with_config(config=RunnableConfig(run_name="format documents"))

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Ты — ассистент службы поддержки интернет-магазина. Отвечай на вопрос "
                "покупателя, используя ТОЛЬКО приведённый фрагмент регламента. Если "
                "ответа в нём нет, честно скажи, что не знаешь. Отвечай кратко, "
                "одним-двумя предложениями.\nРегламент: {context}",
            ),
            ("human", "Вопрос: {question}"),
        ]
    )

    llm = ChatOllama(model=CHAT_MODEL, temperature=0)

    chain = (
            RunnableParallel(context=retriever | format_documents, question=lambda data: data)
            | prompt
            | llm
            | StrOutputParser()
    ).with_config(config=RunnableConfig(run_name="rag chain"))

    return chain, retriever


if __name__ == "__main__":
    if not PDF_PATH.exists():
        raise SystemExit(
            f"Не найден {PDF_PATH.name}. Сгенерируйте его командой "
            "python 09_observability_evaluation/make_sample_pdf.py"
        )

    # Порядок важен: сначала проверка и трейсинг, потом всё остальное.
    ensure_phoenix_running()
    setup_tracing()

    knowledge_chunks = load_documents()
    print(f"Загружено чанков: {len(knowledge_chunks)}\n")

    rag_chain, _ = build_chain(knowledge_chunks)

    for question in QUESTIONS:
        print(f"Вопрос: {question}")
        print(f"Ответ:  {rag_chain.invoke(question)}\n")

    print(
        "Трейсы отправлены в Phoenix. Откройте http://localhost:6006, "
        f"проект {PROJECT_NAME}: там видно дерево спанов, длительность "
        "каждого шага, найденные чанки и потраченные токены — без единой "
        "строки кода, специально написанной ради наблюдаемости."
    )
