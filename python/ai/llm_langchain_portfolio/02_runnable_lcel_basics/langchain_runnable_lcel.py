# llm_langchain_portfolio/02_runnable_lcel_basics/langchain_runnable_lcel.py

"""
langchain_runnable_lcel.py
----------------------------
Та же обработка отзыва клиента, но через Runnable-компоненты LangChain и
синтаксис LCEL (оператор "|").

Что изменилось по сравнению с raw_python_composition.py:
1. Каждый шаг — Runnable-компонент (обычная функция, обёрнутая в
   RunnableLambda, либо LCEL-цепочка "промпт | модель | парсер")
2. Независимые шаги (очистка текста и извлечение оценки, LLM-резюме)
   объединены через RunnableParallel — и ВЫПОЛНЯЮТСЯ ОДНОВРЕМЕННО,
   без единой строчки кода про threading
3. RunnablePassthrough.assign() сохраняет исходный текст отзыва в
   результате, не давая нам потерять его при добавлении новых полей
4. Всё это собирается в одну цепочку через "|" (LCEL) — читается как
   рецепт: "сначала это, при этом параллельно вот это, потом собрать"

Мини-демонстрация в начале файла (run_warmup_demo) показывает механику
Runnable на игрушечном примере — так же, как в материалах курса, — а
основной практический пример (process_review_chain) показывает то же
самое на реальной задаче.

Запуск:
    pip install langchain-ollama langchain-core
    ollama pull llama3.2:latest
    python 02_runnable_lcel_basics/langchain_runnable_lcel.py
"""

import re
import time

from langchain_core.runnables import RunnableLambda, RunnableParallel, RunnablePassthrough
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_ollama import ChatOllama


MODEL_NAME = "llama3.2:latest"

DEFAULT_REVIEW = (
    "Заказывал наушники, доставка была долгая (почти неделя), но сам товар "
    "порадовал — звук отличный, шумоподавление на высоте. Поставлю 4 из 5, "
    "минус балл за доставку."
)


def run_warmup_demo() -> None:
    """
    Игрушечный пример на числах — чтобы увидеть механику Runnable в
    чистом виде, без шума реальной задачи (аналогично тому, как это
    объясняется в материалах курса).
    """
    square = RunnableLambda(lambda x: x ** 2)
    add_ten = RunnableLambda(lambda x: x + 10)

    # RunnableSequence через "|" — шаги применяются один за другим,
    # результат одного становится входом следующего
    sequence = square | add_ten
    print("Разминка: square | add_ten для 5 →", sequence.invoke(5))  # 25 + 10 = 35

    # RunnableParallel — оба шага получают ОДИН И ТОТ ЖЕ вход
    # одновременно, результаты собираются в словарь
    parallel = RunnableParallel(squared=square, plus_ten=add_ten)
    print("Разминка: параллельно square и add_ten для 5 →", parallel.invoke(5))
    print()


def clean_text(raw_text: str) -> str:
    """Та же логика, что и в raw-версии — просто позже обернём её в RunnableLambda."""
    return re.sub(r"\s+", " ", raw_text).strip()


def extract_mentioned_rating(text: str) -> str:
    """Та же логика, что и в raw-версии."""
    match = re.search(r"(\d)\s*(?:из|/)\s*(\d)", text)
    return f"{match.group(1)}/{match.group(2)}" if match else "не указана"


def build_review_chain():
    """
    Собирает LCEL-цепочку обработки отзыва.

    Структура:
      RunnablePassthrough.assign(...) сохраняет ключ "review" (исходный
      текст) и одновременно добавляет три новых ключа — cleaned_review,
      mentioned_rating, llm_summary — вычисляя их ПАРАЛЛЕЛЬНО, потому
      что все три переданы как отдельные Runnable внутри assign().
    """
    llm = ChatOllama(model=MODEL_NAME, temperature=0)

    # LLM-шаг — тоже Runnable-цепочка, собранная через "|"
    summarize_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "Сформулируй суть отзыва клиента одним коротким предложением."),
            ("human", "{review}"),
        ]
    )
    summarize_chain = summarize_prompt | llm | StrOutputParser()

    # RunnablePassthrough.assign запускает все переданные Runnable
    # ПАРАЛЛЕЛЬНО (это тот же механизм, что и в RunnableParallel),
    # и добавляет их результаты к исходному словарю, не теряя "review"
    enrich = RunnablePassthrough.assign(
        cleaned_review=RunnableLambda(lambda data: clean_text(data["review"])),
        mentioned_rating=RunnableLambda(lambda data: extract_mentioned_rating(data["review"])),
        llm_summary=summarize_chain,
    )

    return enrich


if __name__ == "__main__":
    run_warmup_demo()

    review = input("Текст отзыва [Enter — пример по умолчанию]: ").strip() or DEFAULT_REVIEW

    chain = build_review_chain()

    started_at = time.monotonic()
    report = chain.invoke({"review": review})
    elapsed = time.monotonic() - started_at

    print("\n=== Отчёт по отзыву ===")
    for key, value in report.items():
        print(f"{key}: {value}")
    print(f"_elapsed_seconds: {round(elapsed, 2)}")