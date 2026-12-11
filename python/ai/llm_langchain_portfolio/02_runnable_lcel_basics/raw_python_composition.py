# llm_langchain_portfolio/02_runnable_lcel_basics/raw_python_composition.py

"""
raw_python_composition.py
---------------------------
Вариант БЕЗ фреймворка: обрабатываем отзыв клиента тремя независимыми
операциями (очистка текста, извлечение упомянутой оценки, LLM-резюме) и
собираем результат в единый отчёт — обычными функциями и вызовами подряд.

Что здесь приходится делать руками:
1. Самим решать, в каком порядке вызывать шаги, и вручную собирать
   промежуточные результаты в словарь
2. Даже если два шага (очистка текста и извлечение оценки) НЕ зависят
   друг от друга, они всё равно выполняются последовательно — один за
   другим, — потому что обычный Python-код так и работает, если не
   писать отдельно threading/asyncio
3. Если позже понадобится добавить четвёртый независимый шаг —
   переписывать функцию process_review вручную

Запуск:
    pip install ollama
    ollama pull llama3.2:latest
    python 02_runnable_lcel_basics/raw_python_composition.py
"""

import re
import time

import ollama


MODEL_NAME = "llama3.2:latest"

DEFAULT_REVIEW = (
    "Заказывал наушники, доставка была долгая (почти неделя), но сам товар "
    "порадовал — звук отличный, шумоподавление на высоте. Поставлю 4 из 5, "
    "минус балл за доставку."
)


def clean_text(raw_text: str) -> str:
    """Шаг 1: убираем лишние пробелы. Независим от остальных шагов."""
    return re.sub(r"\s+", " ", raw_text).strip()


def extract_mentioned_rating(text: str) -> str:
    """
    Шаг 2: ищем в тексте упоминание оценки вида "4 из 5" или "5/5".
    Тоже независим от остальных шагов — мог бы выполняться параллельно
    с clean_text, но в обычном Python это потребовало бы отдельного кода
    (threading.Thread, concurrent.futures и т.д.), поэтому здесь всё
    выполняется просто одно за другим.
    """
    match = re.search(r"(\d)\s*(?:из|/)\s*(\d)", text)
    return f"{match.group(1)}/{match.group(2)}" if match else "не указана"


def summarize_with_llm(text: str) -> str:
    """
    Шаг 3: просим модель сформулировать суть отзыва одним предложением.
    Единственный "медленный" шаг (сетевой вызов) — именно его было бы
    полезнее всего распараллелить с шагами 1 и 2, но здесь мы просто
    ждём его выполнения, как и всё остальное.
    """
    response = ollama.chat(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": "Сформулируй суть отзыва клиента одним коротким предложением."},
            {"role": "user", "content": text},
        ],
    )
    return response["message"]["content"].strip()


def process_review(raw_review: str) -> dict:
    """
    Собираем отчёт: вызываем три шага строго друг за другом и вручную
    складываем результаты в словарь. Даже независимые шаги (1 и 2) не
    получают никакого преимущества от того, что они независимы — Python
    всё равно выполнит их по порядку.
    """
    started_at = time.monotonic()

    cleaned = clean_text(raw_review)
    rating = extract_mentioned_rating(raw_review)
    summary = summarize_with_llm(raw_review)

    elapsed = time.monotonic() - started_at

    return {
        "original_review": raw_review,   # сохраняем исходный текст вручную
        "cleaned_review": cleaned,
        "mentioned_rating": rating,
        "llm_summary": summary,
        "_elapsed_seconds": round(elapsed, 2),
    }


if __name__ == "__main__":
    review = input("Текст отзыва [Enter — пример по умолчанию]: ").strip() or DEFAULT_REVIEW

    report = process_review(review)

    print("\n=== Отчёт по отзыву ===")
    for key, value in report.items():
        print(f"{key}: {value}")