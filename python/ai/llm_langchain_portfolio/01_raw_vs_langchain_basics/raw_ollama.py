# llm_langchain_portfolio/01_raw_vs_langchain_basics/raw_ollama.py

"""
raw_ollama.py
--------------
Вариант БЕЗ фреймворка: обращаемся к локальной модели Ollama напрямую,
через официальную python-библиотеку `ollama` (тонкая обёртка над HTTP API).

Что здесь приходится делать руками:
1. Самим собирать список сообщений в виде словарей {"role": ..., "content": ...}
2. Самим лезть в структуру ответа, чтобы достать текст
3. Если завтра захотим сменить модель на OpenAI/Mistral — нужно переписывать
   весь блок вызова API, потому что у каждого вендора свой формат ответа

Запуск:
    pip install ollama
    ollama pull llama3.2:latest        # один раз, если модели ещё нет
    python 01_raw_vs_langchain_basics/raw_ollama.py
"""

import ollama

MODEL_NAME = "llama3.2:latest"

DEFAULT_DOMAIN = "программирование"
DEFAULT_QUESTION = "Почему Python называют интерпретируемым языком?"
EXAMPLE_DOMAINS = ["программирование", "история", "кулинария", "космос", "финансы", "психология"]


def ask_with_default(prompt: str, default: str) -> str:
    """
    Спрашивает строку в консоли и показывает значение по умолчанию прямо
    в подсказке, в квадратных скобках — как в привычных CLI (git, npm init).
    Пустой ответ (просто Enter) — используется default.
    """
    raw = input(f"{prompt} [{default}]: ").strip()
    return raw if raw else default


def get_domain_and_question() -> tuple[str, str]:
    """
    Собирает тему и вопрос у пользователя вместо жёстко заданных значений.
    Показывает примеры тем, чтобы не заставлять гадать формат ввода.
    """
    print("=== Свой вопрос эксперту ===")
    print(f"Примеры тем: {', '.join(EXAMPLE_DOMAINS)}")
    print("(просто Enter — берётся значение по умолчанию в квадратных скобках)\n")

    domain = ask_with_default("Тема экспертизы", DEFAULT_DOMAIN)

    # Дефолтный вопрос про Python уместен только для дефолтной темы —
    # если тему сменили, подставляем нейтральный вопрос под новую тему.
    question_default = (
        DEFAULT_QUESTION
        if domain == DEFAULT_DOMAIN
        else f"Расскажи что-нибудь интересное про тему «{domain}»"
    )
    question = ask_with_default(f"Вопрос по теме «{domain}»", question_default)

    return domain, question


def ask_expert(domain: str, question: str) -> str:
    """
    Задаёт вопрос модели, которая выступает в роли эксперта в заданной области.

    Все сообщения собираются вручную в виде списка словарей — это формат,
    который понимает конкретно Ollama API. У OpenAI формат почти такой же,
    но структура ответа уже другая — код ниже придётся переписывать под
    каждого вендора отдельно.
    """
    messages = [
        {
            "role": "system",
            "content": f"Ты эксперт в области {domain}. Отвечай кратко, 2-3 предложения.",
        },
        {"role": "user", "content": question},
    ]

    response = ollama.chat(model=MODEL_NAME, messages=messages)

    # Достаём текст ответа вручную — нужно точно знать структуру словаря,
    # которую вернул именно Ollama. У другого вендора ключи будут другими.
    answer_text = response["message"]["content"]
    return answer_text


def ask_expert_streaming(domain: str, question: str) -> None:
    """
    Тот же запрос, но в потоковом режиме — печатаем ответ по мере генерации.

    Здесь видно главную боль "простого" подхода: нужно вручную включать
    stream=True и писать цикл, который разбирает кусочки JSON.
    """
    messages = [
        {
            "role": "system",
            "content": f"Ты эксперт в области {domain}. Отвечай кратко.",
        },
        {"role": "user", "content": question},
    ]

    stream = ollama.chat(model=MODEL_NAME, messages=messages, stream=True)

    print("Bot: ", end="")
    for chunk in stream:
        # Каждый чанк — это отдельный словарь, и текст надо каждый раз
        # доставать по одному и тому же длинному пути chunk['message']['content']
        if "message" in chunk and "content" in chunk["message"]:
            print(chunk["message"]["content"], end="", flush=True)
    print()


if __name__ == "__main__":
    try:
        domain, question = get_domain_and_question()

        print(f"\nВопрос эксперту по теме «{domain}»: {question}\n")

        print("=== Обычный вызов (invoke-стиль) ===")
        answer = ask_expert(domain, question)
        print("Bot:", answer)

        print("\n=== Потоковый вызов (stream-стиль) ===")
        ask_expert_streaming(domain, question)

    except KeyboardInterrupt:
        print("\n\nПрограмма остановлена пользователем.")
