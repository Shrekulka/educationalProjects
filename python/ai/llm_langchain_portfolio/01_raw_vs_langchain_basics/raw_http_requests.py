# llm_langchain_portfolio/01_raw_vs_langchain_basics/raw_http_requests.py

"""
raw_http_requests.py
---------------------
САМЫЙ низкий уровень из всей серии: обращаемся к Ollama напрямую по HTTP,
через библиотеку `requests`, вообще без каких-либо специализированных
обёрток (даже без библиотеки `ollama`, которая используется в raw_ollama.py).

Ollama при запуске поднимает локальный веб-сервер на localhost:11434.
Всё остальное — что "ollama-библиотека", что "LangChain" — в итоге всё
равно стучится на этот же сервер, просто прячет детали HTTP за удобными
функциями. Здесь мы видим эти детали своими глазами.

Используется endpoint /api/generate (одиночный промпт, без списка
сообщений с ролями, как в /api/chat, который использует ollama.chat() в
raw_ollama.py). Роль эксперта задаётся через отдельное поле "system" —
оно поддерживается тем же /api/generate.

Запуск:
    pip install requests
    ollama pull llama3.2:latest        # один раз, если модели ещё нет
    python 01_raw_vs_langchain_basics/raw_http_requests.py
"""

import json
import requests

OLLAMA_HOST = "localhost"
OLLAMA_PORT = "11434"
MODEL_NAME = "llama3.2:latest"

BASE_URL = f"http://{OLLAMA_HOST}:{OLLAMA_PORT}"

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


def list_installed_models() -> list[str]:
    """
    GET /api/tags — какие модели скачаны локально.
    Это HTTP-эквивалент команды `ollama list` в консоли.
    """
    response = requests.get(f"{BASE_URL}/api/tags", timeout=5)
    data = response.json()
    return [model["name"] for model in data["models"]]


def ask_expert(domain: str, question: str) -> str:
    """
    POST /api/generate со stream=False — ждём весь ответ целиком.

    Важная деталь для сравнения с raw_ollama.py: здесь используется
    endpoint /api/generate, у него ответ лежит в поле "response" (просто
    строка). В /api/chat (используется в raw_ollama.py) поле называется
    "message" -> "content" и там сообщения передаются списком с ролями.
    Роль эксперта здесь задаётся отдельным полем "system", а не первым
    элементом списка сообщений — это особенность именно /api/generate.
    """
    payload = {
        "model": MODEL_NAME,
        "system": f"Ты эксперт в области {domain}. Отвечай кратко, 2-3 предложения.",
        "prompt": question,
        "stream": False,
    }
    response = requests.post(f"{BASE_URL}/api/generate", json=payload, timeout=(5, 300))
    data = response.json()
    return data["response"]


def ask_expert_streaming(domain: str, question: str) -> None:
    """
    POST /api/generate со stream=True — ответ приходит кусками.

    Важный нюанс (взято из реального опыта студентов курса в комментариях):
    нельзя читать поток через response.iter_content(chunk_size=...) —
    произвольный размер чанка может разрезать JSON-объект посередине
    строки, и json.loads() упадёт с JSONDecodeError.

    Правильный способ — iter_lines(): Ollama гарантированно шлёт каждый
    JSON-объект одной строкой, так что построчное чтение никогда не
    ломает JSON.
    """
    payload = {
        "model": MODEL_NAME,
        "system": f"Ты эксперт в области {domain}. Отвечай кратко.",
        "prompt": question,
        "stream": True,
    }
    response = requests.post(f"{BASE_URL}/api/generate", json=payload, stream=True, timeout=(5, 300))

    print("Bot: ", end="")
    for line in response.iter_lines():
        if not line:
            continue  # пропускаем пустые keep-alive строки
        chunk_data = json.loads(line)
        print(chunk_data["response"], end="", flush=True)
    print()


if __name__ == "__main__":
    try:
        print("Установленные модели:", list_installed_models())
        print()

        domain, question = get_domain_and_question()

        print(f"\nВопрос эксперту по теме «{domain}»: {question}\n")

        print("=== Обычный вызов (stream=False) ===")
        print("Bot:", ask_expert(domain, question))

        print("\n=== Потоковый вызов (stream=True) ===")
        ask_expert_streaming(domain, question)

    except KeyboardInterrupt:
        print("\n\nПрограмма остановлена пользователем.")
