"""
phoenix_experiments_langchain.py
-----------------------------------
Та же задача, что и в rule_based_eval_raw.py — оценить качество
RAG-системы по трём критериям, — но оценивают не правила, а другая LLM
(подход LLM-As-A-Judge), а весь процесс ведётся через эксперименты
Arize Phoenix.

Сценарий полностью соответствует двум этапам из материала:
    Этап 1. Получение ответов: вопросы прогоняются через РЕАЛЬНУЮ
            RAG-систему, её ответы и найденный контекст сохраняются в
            датасет Phoenix (функция build_dataset_from_live_runs)
    Этап 2. Оценка качества: над готовым датасетом запускается
            эксперимент с тремя оценщиками (функция main)

Три сущности эксперимента в Phoenix:
    Dataset    — набор примеров (Example) с полями input/output/metadata
    Task       — функция, возвращающая ответ системы для одного примера
    Evaluators — функции, возвращающие численную оценку этого ответа

Судьёй здесь работает та же локальная Ollama, что и основной системой.
В материале для этого берётся платная mistral-large и добавляется
time.sleep(2), чтобы не упереться в лимит бесплатного API, — локальной
модели ни ключ, ни задержка не нужны. Материал сам отмечает, что
судье не так важны скорость и «топовость» модели: его работа —
методично отвечать «да/нет» по чёткому критерию.

ВАЖНО про API. В материале курса используется устаревший интерфейс:
    px.Client(endpoint=...) + client.upload_dataset(...)
    from phoenix.experiments import run_experiment
Актуальный интерфейс живёт в отдельном пакете arize-phoenix-client:
    from phoenix.client import Client
    client.datasets.create_dataset(name=..., dataframe=...)
    client.experiments.run_experiment(dataset=..., task=..., evaluators=[...])
    from phoenix.evals import create_evaluator     # kind="llm" / "code"
Обратите внимание, что kind теперь пишется строчными буквами, а не
"LLM"/"CODE", как в материале.

Ещё одна деталь из материала, которую здесь сознательно исправили: там
оценщик называется «hallucinations rate», но возвращает 1 при вердикте
factual — то есть считает долю ответов БЕЗ галлюцинаций, а не долю
галлюцинаций. Имя метрики и её значение должны совпадать, иначе график
в интерфейсе читается ровно наоборот. Здесь критерий честно назван
grounded_rate: 1 — ответ опирается на регламент, и чем выше, тем лучше,
как и у двух остальных метрик.

Запуск (нужны ДВА терминала):
    pip install arize-phoenix arize-phoenix-client arize-phoenix-evals pandas
    pip install langchain-community langchain-text-splitters pypdf

    # Терминал 1:
    phoenix serve

    # Терминал 2 (пока первый работает):
    ollama pull llama3.2:latest
    ollama pull nomic-embed-text
    python 09_observability_evaluation/phoenix_experiments_langchain.py

    Результаты — на http://localhost:6006 во вкладке Datasets →
    technosklad-answers → Experiments.
"""

import warnings
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pandas as pd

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
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from phoenix.client import Client
from phoenix.evals import create_evaluator


CHAT_MODEL = "llama3.2:latest"
JUDGE_MODEL = "llama3.2:latest"
EMBED_MODEL = "nomic-embed-text"
TOP_K = 3
CHUNK_SIZE = 600
CHUNK_OVERLAP = 150

PHOENIX_URL = "http://localhost:6006"
DATASET_NAME = "technosklad-answers"
EXPERIMENT_NAME = "llm-judge-v1"
PDF_PATH = Path(__file__).resolve().parent / "shop_policy.pdf"

# Вопросы и эталонные ответы. Эталон нужен только критерию
# correctness — двум другим достаточно контекста, который система
# нашла сама.
QUESTIONS = [
    {
        "question": "Сколько дней есть на возврат товара?",
        "expected": "14 календарных дней с момента получения товара.",
    },
    {
        "question": "Какая гарантия на стиральную машину?",
        "expected": "2 года с момента покупки.",
    },
    {
        "question": "Во сколько работает служба поддержки?",
        "expected": "Ежедневно с 9:00 до 21:00 по московскому времени.",
    },
    {
        "question": "От какой суммы доставка бесплатная?",
        "expected": "От 3000 рублей.",
    },
    {
        "question": "Можно ли оплатить заказ криптовалютой?",
        "expected": "В регламенте нет информации об оплате криптовалютой.",
    },
]

# Промпты судьи. Каждый требует ответить ОДНИМ словом — иначе разбирать
# вердикт пришлось бы регулярками, а это вернуло бы нас к недостаткам
# оценки на правилах.
GROUNDED_PROMPT = """Тебе дан вопрос, фрагмент документа и ответ системы на этот вопрос.
Определи, опирается ли ответ на фрагмент документа или содержит выдуманную информацию.
Ответь ОДНИМ словом: "grounded" если весь ответ следует из фрагмента,
или "hallucinated" если ответ содержит факты, которых в фрагменте нет.
Честное признание "не знаю", когда в фрагменте действительно нет ответа, считается grounded.
Не пиши ничего, кроме одного слова.

Вопрос: {question}
Фрагмент документа: {context}
Ответ системы: {answer}

Твой вердикт:"""

RELEVANCE_PROMPT = """Тебе дан вопрос пользователя и фрагмент документа, найденный поисковой системой.
Определи, содержит ли фрагмент информацию, нужную для ответа на вопрос.
Ответь ОДНИМ словом: "relevant" или "irrelevant".
Не пиши ничего, кроме одного слова.

Вопрос: {question}
Фрагмент документа: {context}

Твой вердикт:"""

CORRECTNESS_PROMPT = """Тебе дан вопрос, эталонный ответ и ответ системы.
Определи, совпадает ли ответ системы с эталонным по смыслу.
Различия в формулировках допустимы, важно совпадение фактов.
Ответь ОДНИМ словом: "correct" или "incorrect".
Не пиши ничего, кроме одного слова.

Вопрос: {question}
Эталонный ответ: {expected}
Ответ системы: {answer}

Твой вердикт:"""


class PrefixedOllamaEmbeddings(Embeddings):
    """
    Обёртка над OllamaEmbeddings, добавляющая префиксы nomic-embed-text.

    Та же обёртка, что и в проекте 07 и в phoenix_tracing_langchain.py:
    модель ожидает search_document: для документов и search_query: для
    запросов, сама OllamaEmbeddings их не подставляет.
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


def load_documents(path: Path = PDF_PATH) -> list[Document]:
    """
    Загружает PDF-регламент и режет его на чанки.

    :param path: путь до PDF-файла.
    :return: список чанков как Document с указанием источника.
    """
    pages = PyPDFLoader(str(path)).load()
    full_text = "\n".join(page.page_content for page in pages)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, add_start_index=True
    )
    return [
        Document(page_content=chunk, metadata={"source": path.name, "chunk": number})
        for number, chunk in enumerate(splitter.split_text(full_text))
    ]


def ensure_phoenix_running(base_url: str = PHOENIX_URL) -> None:
    """
    Проверяет, что Phoenix-сервер отвечает, прежде чем что-либо в него отправлять.

    Без этой проверки этап 1 успевает целиком отработать (RAG-система
    отвечает на все вопросы) и падает необработанным traceback только на
    последней строке, где датасет реально загружается на сервер — из
    самого исключения (httpx.ConnectError) не сразу очевидно, что
    причина именно в незапущенном `phoenix serve`, а не в сети или
    другой конфигурации.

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


def build_rag_parts(documents: list[Document]):
    """
    Собирает retriever и цепочку ответа по отдельности.

    Разделение нужно потому, что в датасет требуется положить не только
    ответ системы, но и найденный ею контекст: без контекста нельзя
    оценить ни grounding, ни релевантность поиска. Тот же приём, что и
    build_answer_chain()/build_rag_chain() в проекте 07.

    :param documents: чанки базы знаний.
    :return: кортеж (retriever, цепочка ответа), где цепочка принимает
        словарь с ключами context и question.
    """
    embeddings = PrefixedOllamaEmbeddings(OllamaEmbeddings(model=EMBED_MODEL))
    vectorstore = InMemoryVectorStore.from_documents(documents, embedding=embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": TOP_K})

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
    answer_chain = prompt | ChatOllama(model=CHAT_MODEL, temperature=0) | StrOutputParser()
    return retriever, answer_chain


def build_dataset_from_live_runs(client: Client) -> object:
    """
    Этап 1: прогоняет вопросы через реальную RAG-систему и сохраняет
    результаты как датасет Phoenix.

    Именно живой прогон, а не заранее заготовленные ответы: датасет
    отражает поведение системы в её текущем виде, поэтому после любого
    изменения (другая модель, другой chunk_size) достаточно перезапустить
    файл и сравнить эксперименты между собой в интерфейсе.

    :param client: клиент Phoenix.
    :return: созданный датасет.
    """
    documents = load_documents()
    print(f"Загружено чанков: {len(documents)}")

    retriever, answer_chain = build_rag_parts(documents)

    rows = []
    for item in QUESTIONS:
        question = item["question"]
        found = retriever.invoke(question)
        context = "\n\n".join(doc.page_content for doc in found)
        answer = answer_chain.invoke({"context": context, "question": question})
        print(f"  {question}\n    → {answer}")
        rows.append(
            {
                "question": question,
                "answer": answer,
                "context": context,
                "expected": item["expected"],
            }
        )

    dataframe = pd.DataFrame(rows)
    return client.datasets.create_dataset(
        name=DATASET_NAME,
        dataframe=dataframe,
        input_keys=["question"],
        output_keys=["answer"],
        metadata_keys=["context", "expected"],
    )


def build_judge():
    """
    Создаёт цепочку-судью: промпт подставляется снаружи, на выходе —
    одно слово вердикта в нижнем регистре.

    :return: функция, принимающая шаблон промпта и подстановки и
        возвращающая вердикт.
    """
    llm = ChatOllama(model=JUDGE_MODEL, temperature=0)
    parser = StrOutputParser()

    def judge(template: str, **values) -> str:
        """Подставляет значения в шаблон, спрашивает судью и нормализует вердикт."""
        chain = ChatPromptTemplate.from_template(template) | llm | parser
        return chain.invoke(values).strip().strip(".\"'").lower()

    return judge


judge_verdict = build_judge()


@create_evaluator(name="grounded_rate", kind="llm")
def grounded_rate(input: dict, output: dict, metadata: dict) -> int:
    """
    Опирается ли ответ на найденный фрагмент регламента.

    Прямая замена критерия «галлюцинации» из материала, но с честным
    именем: 1 — ответ обоснован контекстом, 0 — модель что-то выдумала.
    Чем выше значение, тем лучше — как и у двух других метрик.

    :param input: поля input примера (здесь — question).
    :param output: результат Task (здесь — answer).
    :param metadata: метаданные примера (здесь — context и expected).
    :return: 1 если ответ обоснован, иначе 0.
    """
    verdict = judge_verdict(
        GROUNDED_PROMPT,
        question=input["question"],
        context=metadata["context"],
        answer=output["answer"],
    )
    return int(verdict.startswith("grounded"))


@create_evaluator(name="retrieval_relevance", kind="llm")
def retrieval_relevance(input: dict, metadata: dict) -> int:
    """
    Содержит ли найденный контекст информацию, нужную для ответа.

    Оценивает работу retriever'а отдельно от работы LLM: если этот
    критерий низкий, чинить надо поиск (chunk_size, k, модель
    эмбеддингов), а не промпт генерации.

    :param input: поля input примера (здесь — question).
    :param metadata: метаданные примера (здесь — context и expected).
    :return: 1 если контекст релевантен, иначе 0.
    """
    verdict = judge_verdict(
        RELEVANCE_PROMPT,
        question=input["question"],
        context=metadata["context"],
    )
    return int(verdict.startswith("relevant"))


@create_evaluator(name="correctness", kind="llm")
def correctness(input: dict, output: dict, metadata: dict) -> int:
    """
    Совпадает ли ответ системы с эталонным по смыслу.

    Главное преимущество перед проверкой на правилах из
    rule_based_eval_raw.py: судья засчитает ответ «в течение двух
    недель» при эталоне «14 дней», тогда как поиск подстроки — нет.

    :param input: поля input примера (здесь — question).
    :param output: результат Task (здесь — answer).
    :param metadata: метаданные примера (здесь — context и expected).
    :return: 1 если ответ верен по смыслу, иначе 0.
    """
    verdict = judge_verdict(
        CORRECTNESS_PROMPT,
        question=input["question"],
        expected=metadata["expected"],
        answer=output["answer"],
    )
    return int(verdict.startswith("correct"))


def get_output(expected: dict) -> dict:
    """
    Task эксперимента: возвращает ответ, уже сохранённый в датасете.

    Ответы получены на этапе 1 живым прогоном, поэтому заново вызывать
    систему не нужно. Если бы в датасете лежали только вопросы, именно
    здесь и вызывалась бы RAG-цепочка.

    Важно про имя параметра: у Task-функций Phoenix допустимые имена —
    только input, expected, reference, metadata, example — "output" в
    их числе НЕТ, хотя у оценщиков (evaluators) оно как раз есть и
    означает совсем другое: то, что Task вернула. "expected" и
    "reference" — синонимы, оба означают поле output примера датасета
    (здесь это не эталон для сравнения, а просто то место, где хранится
    уже готовый ответ). Если параметр назвать, например, "output", как
    в предыдущей версии этого файла, проверка сигнатуры это не
    отловит — она проверяет имена только когда параметров больше
    одного, — а привязка тихо подставит вместо него example["input"], и
    результат будет содержать вопрос вместо ответа: оценщики получат
    словарь без ключа "answer" и упадут с KeyError только во время
    самого прогона.

    :param expected: поле output примера датасета — здесь это уже
        готовый ответ системы с этапа 1, а не эталон для сравнения.
    :return: словарь с ответом системы.
    """
    return dict(expected)


if __name__ == "__main__":
    if not PDF_PATH.exists():
        raise SystemExit(
            f"Не найден {PDF_PATH.name}. Сгенерируйте его командой "
            "python 09_observability_evaluation/make_sample_pdf.py"
        )

    ensure_phoenix_running()
    phoenix_client = Client(base_url=PHOENIX_URL)

    print("Этап 1: прогоняю вопросы через RAG-систему и собираю датасет...")
    dataset = build_dataset_from_live_runs(phoenix_client)
    print(f"\nДатасет {DATASET_NAME} создан.\n")

    print("Этап 2: запускаю эксперимент с LLM-судьёй (это заметно дольше — "
          "по одному вызову модели на каждый критерий каждого примера)...")
    experiment = phoenix_client.experiments.run_experiment(
        dataset=dataset,
        task=get_output,
        evaluators=[grounded_rate, retrieval_relevance, correctness],
        experiment_name=EXPERIMENT_NAME,
    )

    print(
        f"\nГотово. Результаты: {PHOENIX_URL} → Datasets → {DATASET_NAME} → "
        f"Experiments → {EXPERIMENT_NAME}. Там видно среднее по каждому "
        "критерию и разбор каждого примера: какой ответ дала система, "
        "какой вердикт вынес судья и на каком контексте."
    )
