"""
manual_tracing_raw.py
------------------------
Нюанс 1: наблюдаемость (observability) LLM-приложения — без фреймворка.

Задача та же, что и в phoenix_tracing_langchain.py: увидеть, что
происходит внутри RAG-пайплайна — сколько работал каждый шаг, что было у
него на входе и выходе, какие чанки подтянул retriever, сколько токенов
потратила LLM. Здесь всё это собирается вручную.

Терминология трейсинга (одинаковая и здесь, и в Phoenix):
    Span  — одна операция пайплайна (загрузка PDF, поиск, вызов LLM)
    Trace — весь путь одного запроса, то есть набор связанных спанов

Что приходится делать руками:
1. Самим оборачивать каждый шаг замером времени (класс Span ниже) —
   в LangChain-версии ни одной такой обёртки нет, LangChainInstrumentor
   перехватывает шаги автоматически
2. Самим придумывать, что считать спаном, и не забыть обернуть каждый шаг
3. Самим доставать метрики токенов из ответа Ollama
4. Самим сохранять трейс (здесь — в trace.jsonl) и самим его читать:
   готового веб-интерфейса нет, а разбирать длинный лог глазами утомительно
   — ровно та проблема, ради которой и существуют инструменты вроде Phoenix

Здесь же вручную реализованы загрузка PDF и нарезка на чанки — в проекте
07 этого не было, потому что документы были короткими и заведомо
помещались в один чанк.

Запуск (Phoenix НЕ нужен — весь смысл файла в том, что его нет):
    pip install ollama pypdf numpy
    ollama pull llama3.2:latest
    ollama pull nomic-embed-text
    python 09_observability_evaluation/manual_tracing_raw.py
"""

import json
import time
import uuid
from pathlib import Path

import numpy as np
import ollama
from pypdf import PdfReader


CHAT_MODEL = "llama3.2:latest"
EMBED_MODEL = "nomic-embed-text"
TOP_K = 3
CHUNK_SIZE = 600
CHUNK_OVERLAP = 150

PDF_PATH = Path(__file__).resolve().parent / "shop_policy.pdf"
TRACE_PATH = Path(__file__).resolve().parent / "trace.jsonl"

QUESTIONS = [
    "Сколько дней есть на возврат товара и когда вернут деньги?",
    "Какая гарантия на стиральную машину?",
    "Во сколько работает служба поддержки?",
]


class Span:
    """
    Контекстный менеджер, замеряющий одну операцию пайплайна.

    Минимальный аналог спана из настоящих систем трейсинга: фиксирует
    имя операции, время начала и конца, вход, выход и метаданные
    (например, число токенов). Все спаны одного запроса складываются в
    общий список trace и получают одинаковый trace_id.

    Использование:
        with Span("retrieve", trace, query=question) as span:
            ...
            span.set_output(результат)
    """

    def __init__(self, name: str, trace: list[dict], **inputs) -> None:
        """
        :param name: имя операции, попадёт в лог и в файл трейса.
        :param trace: общий список спанов текущего запроса, куда будет
            добавлен результат замера.
        :param inputs: входные данные операции, сохраняются как есть.
        """
        self.name = name
        self.trace = trace
        self.inputs = inputs
        self.output = None
        self.metadata: dict = {}
        self.start = 0.0

    def __enter__(self) -> "Span":
        """Запоминает момент старта операции."""
        self.start = time.perf_counter()
        return self

    def set_output(self, output) -> None:
        """Сохраняет результат операции, чтобы он попал в трейс."""
        self.output = output

    def set_metadata(self, **metadata) -> None:
        """Добавляет к спану произвольные метрики, например число токенов."""
        self.metadata.update(metadata)

    def __exit__(self, exc_type, exc_value, traceback) -> bool:
        """
        Закрывает спан: считает длительность, печатает строку в консоль и
        добавляет запись в общий трейс. Исключения не подавляет — если
        шаг упал, факт падения записывается в спан и ошибка летит дальше.
        """
        duration = time.perf_counter() - self.start
        self.trace.append(
            {
                "span": self.name,
                "duration_sec": round(duration, 3),
                "inputs": self.inputs,
                "output": self.output,
                "metadata": self.metadata,
                "error": None if exc_type is None else f"{exc_type.__name__}: {exc_value}",
            }
        )
        status = "OK" if exc_type is None else "ERROR"
        print(f"  [{status}] {self.name:<22} {duration:6.2f} c  {self.metadata or ''}")
        return False


def load_pdf_text(path: Path) -> str:
    """
    Извлекает текст из всех страниц PDF через pypdf.

    Ручной аналог PyPDFLoader из LangChain: тот возвращает список
    Document по одному на страницу, здесь же просто склеиваем страницы
    в одну строку.

    :param path: путь до PDF-файла.
    :return: текст документа целиком.
    """
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() for page in reader.pages)


def split_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """
    Нарезает текст на пересекающиеся чанки фиксированной длины.

    Упрощённый аналог RecursiveCharacterTextSplitter: тот пытается
    резать по абзацам, потом по предложениям и только в крайнем случае
    по символам, здесь же граница всегда по символам, с небольшим
    сдвигом до ближайшего пробела, чтобы не рвать слова пополам.
    Перекрытие нужно, чтобы факт, попавший на стык чанков, не потерялся.

    :param text: исходный текст документа.
    :param chunk_size: максимальная длина чанка в символах.
    :param overlap: сколько символов конца предыдущего чанка повторяется
        в начале следующего.
    :return: список чанков.
    """
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            space = text.rfind(" ", start, end)
            if space > start:
                end = space
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def embed_documents(chunks: list[str]) -> np.ndarray:
    """
    Векторизует чанки базы знаний.

    Префикс search_document: обязателен для nomic-embed-text: без него
    модель не различает роль текста (документ или запрос) и ранжирование
    заметно портится — та же причина, что и в проекте 07.

    :param chunks: тексты чанков.
    :return: матрица векторов формы (число чанков, размерность модели).
    """
    vectors = [
        ollama.embeddings(model=EMBED_MODEL, prompt=f"search_document: {chunk}")["embedding"]
        for chunk in chunks
    ]
    return np.array(vectors)


def embed_query(query: str) -> np.ndarray:
    """Векторизует вопрос пользователя с парным префиксом search_query:."""
    response = ollama.embeddings(model=EMBED_MODEL, prompt=f"search_query: {query}")
    return np.array(response["embedding"])


def retrieve(query_vector: np.ndarray, matrix: np.ndarray, chunks: list[str], k: int = TOP_K) -> list[tuple[str, float]]:
    """
    Находит k ближайших к запросу чанков по косинусной близости.

    :param query_vector: вектор вопроса.
    :param matrix: матрица векторов всех чанков.
    :param chunks: тексты чанков в том же порядке, что и строки матрицы.
    :param k: сколько чанков вернуть.
    :return: список пар (текст чанка, значение близости), по убыванию
        близости.
    """
    scores = matrix @ query_vector / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_vector))
    order = np.argsort(scores)[::-1][:k]
    return [(chunks[i], float(scores[i])) for i in order]


def generate_answer(question: str, context: str) -> dict:
    """
    Генерирует ответ на вопрос по найденному контексту.

    :param question: вопрос пользователя.
    :param context: склеенные тексты найденных чанков.
    :return: полный ответ Ollama — нужен целиком, а не только текст,
        потому что из него же достаются метрики токенов для спана.
    """
    system_prompt = (
        "Ты — ассистент службы поддержки интернет-магазина. Отвечай на вопрос "
        "покупателя, используя ТОЛЬКО приведённый ниже фрагмент регламента. "
        "Если ответа в нём нет, честно скажи, что не знаешь. Отвечай кратко, "
        "одним-двумя предложениями.\n\n"
        f"Регламент:\n{context}"
    )
    return ollama.chat(
        model=CHAT_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ],
        options={"temperature": 0},
    )


def answer_with_trace(question: str, matrix: np.ndarray, chunks: list[str]) -> tuple[str, list[dict]]:
    """
    Прогоняет один вопрос через пайплайн, оборачивая каждый шаг в Span.

    Именно эта функция — суть raw-версии: в LangChain-варианте такой
    функции нет вообще, потому что инструментирование там внешнее и в
    код пайплайна не вмешивается.

    :param question: вопрос пользователя.
    :param matrix: матрица векторов чанков (считается один раз заранее).
    :param chunks: тексты чанков.
    :return: кортеж (ответ модели, трейс — список спанов этого запроса).
    """
    trace: list[dict] = []
    trace_id = uuid.uuid4().hex[:8]
    print(f"\nТрейс {trace_id}: {question}")

    with Span("embed_query", trace, question=question) as span:
        query_vector = embed_query(question)
        span.set_output(f"вектор размерности {len(query_vector)}")

    with Span("retrieve", trace, question=question, k=TOP_K) as span:
        found = retrieve(query_vector, matrix, chunks)
        span.set_output([{"score": round(score, 4), "text": text} for text, score in found])
        span.set_metadata(top_score=round(found[0][1], 4))

    context = "\n\n".join(text for text, _ in found)

    with Span("generate_answer", trace, question=question, context_chars=len(context)) as span:
        response = generate_answer(question, context)
        answer = response["message"]["content"]
        span.set_output(answer)
        # Ollama отдаёт счётчики токенов прямо в ответе; в Phoenix
        # эти же числа появляются в карточке спана сами собой.
        span.set_metadata(
            prompt_tokens=response.get("prompt_eval_count"),
            completion_tokens=response.get("eval_count"),
        )

    for record in trace:
        record["trace_id"] = trace_id
    return answer, trace


def write_trace(records: list[dict], path: Path = TRACE_PATH) -> None:
    """
    Дописывает спаны в JSONL-файл — по одному JSON-объекту на строку.

    Это и есть «централизованное хранилище» трейсов в миниатюре. В
    Phoenix его роль играет локальный сервер, а читать данные можно в
    веб-интерфейсе вместо разбора файла глазами.

    :param records: спаны, которые нужно сохранить.
    :param path: путь до файла трейсов.
    """
    with path.open("a", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    if not PDF_PATH.exists():
        raise SystemExit(
            f"Не найден {PDF_PATH.name}. Сгенерируйте его командой "
            "python 09_observability_evaluation/make_sample_pdf.py"
        )

    index_trace: list[dict] = []

    with Span("load_pdf", index_trace, path=PDF_PATH.name) as span:
        full_text = load_pdf_text(PDF_PATH)
        span.set_output(f"{len(full_text)} символов")

    with Span("split_text", index_trace, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP) as span:
        text_chunks = split_text(full_text)
        span.set_output(f"{len(text_chunks)} чанков")
        span.set_metadata(chunks=len(text_chunks))

    with Span("embed_documents", index_trace, chunks=len(text_chunks)) as span:
        embedding_matrix = embed_documents(text_chunks)
        span.set_output(f"матрица {embedding_matrix.shape}")

    for record in index_trace:
        record["trace_id"] = "indexing"
    write_trace(index_trace)

    for user_question in QUESTIONS:
        model_answer, question_trace = answer_with_trace(user_question, embedding_matrix, text_chunks)
        write_trace(question_trace)
        print(f"  Ответ: {model_answer}")

    print(
        f"\nТрейсы дописаны в {TRACE_PATH.name}. Чтобы понять, где именно "
        "пайплайн тормозит или ошибается, этот файл придётся читать "
        "вручную — сравните с веб-интерфейсом в phoenix_tracing_langchain.py."
    )
