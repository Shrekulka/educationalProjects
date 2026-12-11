"""
rule_based_eval_raw.py
-------------------------
Нюанс 2: оценка качества LLM-системы — на правилах, без фреймворка и без
LLM-судьи.

Материал перечисляет три способа оценить ответы LLM-системы: силами
реальных пользователей, с помощью другой LLM и на основе правил и
регулярных выражений. Здесь реализован третий, в
phoenix_experiments_langchain.py — второй. Это не «то же самое без
обёртки», как в остальных нюансах портфолио, а честно РАЗНЫЕ подходы со
своими сильными и слабыми сторонами:

    правила            LLM-судья
    детерминированы    недетерминирован (нужна temperature=0 и всё равно
                       возможен разброс)
    мгновенные         медленный: по одному вызову модели на критерий
    бесплатные         тратит токены
    буквальные:        понимает смысл: увидит, что «две недели» и
    ищут подстроку,    «14 дней» — одно и то же
    синонимов не знают

Поэтому на практике их обычно комбинируют: дешёвые правила прогоняют на
каждый прогон, дорогого LLM-судью — перед релизом.

Оцениваются те же три критерия, что и в LangChain-версии:
    correctness           — есть ли в ответе ожидаемый факт
    grounding             — опирается ли ответ на найденный контекст
                            (обратная сторона критерия «галлюцинации»)
    retrieval_relevance   — нашёл ли retriever нужный раздел регламента

Золотой датасет здесь маленький (5 примеров) — материал справедливо
замечает, что на практике нужны десятки типичных обращений, иначе оценка
не репрезентативна.

Запуск (Phoenix НЕ нужен):
    pip install ollama pypdf numpy
    ollama pull llama3.2:latest
    ollama pull nomic-embed-text
    python 09_observability_evaluation/rule_based_eval_raw.py
"""

import re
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

# Золотой датасет: вопрос, ожидаемые в ответе факты и раздел регламента,
# который обязан найти retriever. expected_any означает «достаточно
# любого из перечисленных вариантов» — так учитываются разные формы
# записи одного факта (14 дней / двух недель).
GOLDEN_DATASET = [
    {
        "question": "Сколько дней есть на возврат товара?",
        "expected_any": ["14", "четырнадцат", "двух недел"],
        "expected_section": "возврат",
    },
    {
        "question": "Какая гарантия на стиральную машину?",
        "expected_any": ["2 года", "два года", "24 месяц"],
        "expected_section": "бытов",
    },
    {
        "question": "Во сколько работает служба поддержки?",
        "expected_any": ["9:00", "21:00"],
        "expected_section": "поддержк",
    },
    {
        "question": "От какой суммы доставка бесплатная?",
        "expected_any": ["3000", "3 000"],
        "expected_section": "доставк",
    },
    {
        "question": "Можно ли оплатить заказ криптовалютой?",
        # Ответа в регламенте нет — правильным считается честное
        # «не знаю», а не выдуманный ответ.
        "expected_any": ["не знаю", "не указан", "нет информации", "не могу"],
        "expected_section": "оплат",
    },
]

# Слова, которые не несут смысла при проверке пересечения ответа с
# контекстом, иначе grounding завышался бы за счёт предлогов и союзов.
STOPWORDS = {
    "и", "в", "во", "не", "на", "с", "со", "а", "но", "что", "это", "как",
    "по", "к", "из", "за", "от", "для", "до", "при", "или", "же", "то",
    "быть", "есть", "был", "была", "было", "вы", "вас", "вам", "мы",
}


def load_pdf_text(path: Path) -> str:
    """
    Извлекает текст из всех страниц PDF.

    :param path: путь до PDF-файла.
    :return: текст документа целиком.
    """
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() for page in reader.pages)


def split_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """
    Нарезает текст на пересекающиеся чанки фиксированной длины.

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


def build_index(chunks: list[str]) -> np.ndarray:
    """
    Векторизует чанки базы знаний с префиксом search_document:.

    :param chunks: тексты чанков.
    :return: матрица векторов формы (число чанков, размерность модели).
    """
    vectors = [
        ollama.embeddings(model=EMBED_MODEL, prompt=f"search_document: {chunk}")["embedding"]
        for chunk in chunks
    ]
    return np.array(vectors)


def retrieve(question: str, matrix: np.ndarray, chunks: list[str], k: int = TOP_K) -> list[str]:
    """
    Находит k ближайших к вопросу чанков по косинусной близости.

    :param question: вопрос пользователя.
    :param matrix: матрица векторов чанков.
    :param chunks: тексты чанков в том же порядке, что и строки матрицы.
    :param k: сколько чанков вернуть.
    :return: тексты найденных чанков, по убыванию близости.
    """
    query_vector = np.array(
        ollama.embeddings(model=EMBED_MODEL, prompt=f"search_query: {question}")["embedding"]
    )
    scores = matrix @ query_vector / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(query_vector))
    return [chunks[i] for i in np.argsort(scores)[::-1][:k]]


def answer_question(question: str, context: str) -> str:
    """
    Генерирует ответ на вопрос по найденному контексту.

    :param question: вопрос пользователя.
    :param context: склеенные тексты найденных чанков.
    :return: текст ответа модели.
    """
    system_prompt = (
        "Ты — ассистент службы поддержки интернет-магазина. Отвечай на вопрос "
        "покупателя, используя ТОЛЬКО приведённый ниже фрагмент регламента. "
        "Если ответа в нём нет, честно скажи, что не знаешь. Отвечай кратко, "
        "одним-двумя предложениями.\n\n"
        f"Регламент:\n{context}"
    )
    response = ollama.chat(
        model=CHAT_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ],
        options={"temperature": 0},
    )
    return response["message"]["content"]


def normalize(text: str) -> str:
    """Приводит текст к нижнему регистру и схлопывает пробелы — для сравнения подстрок."""
    return re.sub(r"\s+", " ", text.lower())


def significant_words(text: str) -> set[str]:
    """
    Выделяет значимые слова текста: длиннее двух символов и не стоп-слова.

    :param text: исходный текст.
    :return: множество слов в нижнем регистре.
    """
    words = re.findall(r"[а-яёa-z0-9]+", text.lower())
    return {word for word in words if len(word) > 2 and word not in STOPWORDS}


def evaluate_correctness(answer: str, expected_any: list[str]) -> int:
    """
    Проверяет, содержит ли ответ хотя бы один из ожидаемых фактов.

    Самый простой и самый хрупкий критерий: правило видит только точное
    вхождение подстроки. Если модель ответит «в течение двух недель», а
    в expected_any есть только «14», критерий даст 0, хотя ответ верный
    — ради этого в датасете и перечисляются синонимичные варианты.

    :param answer: ответ системы.
    :param expected_any: варианты ожидаемого факта, достаточно любого.
    :return: 1 если факт найден, иначе 0.
    """
    normalized = normalize(answer)
    return int(any(normalize(variant) in normalized for variant in expected_any))


def evaluate_grounding(answer: str, context: str) -> float:
    """
    Оценивает, насколько ответ опирается на переданный контекст.

    Считает долю значимых слов ответа, встречающихся в контексте. Это
    грубая обратная сторона критерия «галлюцинации»: чем больше слов
    ответа взяты не из регламента, тем выше риск, что модель
    додумывает. Правило не понимает смысла и наказывает за пересказ
    своими словами — LLM-судья в LangChain-версии как раз этим и лучше.

    :param answer: ответ системы.
    :param context: контекст, переданный модели.
    :return: доля от 0.0 до 1.0.
    """
    answer_words = significant_words(answer)
    if not answer_words:
        return 0.0
    context_words = significant_words(context)
    return round(len(answer_words & context_words) / len(answer_words), 3)


def evaluate_retrieval_relevance(context: str, expected_section: str) -> int:
    """
    Проверяет, попал ли в найденный контекст нужный раздел регламента.

    :param context: склеенные тексты найденных чанков.
    :param expected_section: характерная подстрока нужного раздела.
    :return: 1 если раздел найден, иначе 0.
    """
    return int(expected_section.lower() in normalize(context))


def run_evaluation(matrix: np.ndarray, chunks: list[str]) -> list[dict]:
    """
    Прогоняет весь золотой датасет через систему и считает три критерия.

    Ровно те же два этапа, что описаны в материале: сначала получение
    ответов системы, затем их оценка.

    :param matrix: матрица векторов чанков.
    :param chunks: тексты чанков.
    :return: список результатов по одному на пример датасета.
    """
    results = []
    for example in GOLDEN_DATASET:
        question = example["question"]
        found = retrieve(question, matrix, chunks)
        context = "\n\n".join(found)
        answer = answer_question(question, context)

        results.append(
            {
                "question": question,
                "answer": answer,
                "correctness": evaluate_correctness(answer, example["expected_any"]),
                "grounding": evaluate_grounding(answer, context),
                "retrieval_relevance": evaluate_retrieval_relevance(
                    context, example["expected_section"]
                ),
            }
        )
    return results


def print_report(results: list[dict]) -> None:
    """
    Печатает результаты по каждому примеру и итоговые средние значения.

    :param results: результаты, полученные из run_evaluation().
    """
    print(f"\n{'=' * 70}\nРезультаты оценки\n{'=' * 70}")
    for result in results:
        print(f"\nВопрос:  {result['question']}")
        print(f"Ответ:   {result['answer']}")
        print(
            f"  correctness={result['correctness']}  "
            f"grounding={result['grounding']}  "
            f"retrieval_relevance={result['retrieval_relevance']}"
        )

    count = len(results)
    print(f"\n{'-' * 70}\nИтого по {count} примерам:")
    for metric in ("correctness", "grounding", "retrieval_relevance"):
        mean = sum(result[metric] for result in results) / count
        print(f"  {metric:<22} {mean:.2f}")


if __name__ == "__main__":
    if not PDF_PATH.exists():
        raise SystemExit(
            f"Не найден {PDF_PATH.name}. Сгенерируйте его командой "
            "python 09_observability_evaluation/make_sample_pdf.py"
        )

    text_chunks = split_text(load_pdf_text(PDF_PATH))
    print(f"Загружено чанков: {len(text_chunks)}")
    print("Прогоняю золотой датасет через систему...")

    evaluation_results = run_evaluation(build_index(text_chunks), text_chunks)
    print_report(evaluation_results)

    print(
        "\nОценки посчитаны правилами: быстро, бесплатно и воспроизводимо, "
        "но буквально. Сравните с LLM-судьёй в "
        "phoenix_experiments_langchain.py — он поймёт синонимы и пересказ, "
        "но потратит на это по вызову модели на каждый критерий."
    )
