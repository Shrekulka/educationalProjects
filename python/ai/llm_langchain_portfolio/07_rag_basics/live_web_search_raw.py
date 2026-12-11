"""
live_web_search_raw.py
-------------------------
Нюанс 2: живой веб-поиск вместо статичной локальной базы знаний — без
фреймворка.

Нюанс 1 (local_knowledge_base_*.py) решает RAG по неизменному набору
документов, зашитому прямо в коде, — такой подход в принципе не может
ответить на вопрос, ответ на который меняется каждый день (погода, курс
валют, свежие новости). Здесь вместо векторного поиска по локальной базе
используется Tavily Search API — поисковый сервис, спроектированный
специально для LLM- и агентных систем: он сам отдаёт уже очищенный,
готовый для вставки в промпт текст найденных страниц, а не сырую HTML-
выдачу, которую пришлось бы парсить самостоятельно.

Что здесь приходится делать руками:
1. Самим формировать HTTP-запрос к Tavily (заголовки, тело, эндпоинт) —
   тот же уровень, что и raw_http_requests.py в проекте 01, только для
   стороннего сервиса вместо Ollama; сама библиотека tavily-python (или
   обёртка LangChain) здесь не используется
2. Самим разбирать JSON-ответ и вручную собирать текст найденных
   результатов в контекст для промпта, с указанием источника (URL)
3. Поиск вызывается прямо ВНУТРИ answer_question() — в LangChain-версии
   то же самое место в пайплайне занимает `search_tool | format_search_results`
   через оператор `|`, здесь эта связка не выражена отдельной конструкцией

Ключ можно задать двумя способами — через переменную окружения в
терминале (`export TAVILY_API_KEY=...`) или через файл `.env` рядом со
скриптом (`TAVILY_API_KEY=tvly-...`) — файл `.env` автоматически
подхватывается через `python-dotenv`, ничего дополнительно донастраивать
не нужно.

Получить бесплатный API-ключ (1000 запросов в месяц): https://tavily.com

Запуск:
    pip install requests ollama python-dotenv
    export TAVILY_API_KEY="ваш_ключ"          # или .env-файл рядом со скриптом
    ollama pull llama3.2:latest
    python 07_rag_basics/live_web_search_raw.py
"""

import os

import ollama
import requests
from dotenv import load_dotenv

load_dotenv()  # подхватывает переменные из .env, если он есть рядом со скриптом; если файла нет — просто ничего не делает


CHAT_MODEL = "llama3.2:latest"
TAVILY_URL = "https://api.tavily.com/search"
MAX_RESULTS = 5


def search_web(query: str, api_key: str, max_results: int = MAX_RESULTS) -> list[dict]:
    """
    POST-запрос к Tavily Search API. Ключ передаётся в заголовке
    Authorization в формате "Bearer <ключ>" — это единственный
    поддерживаемый сейчас способ; более старый вариант с полем "api_key"
    прямо в теле запроса Tavily уже не рекомендует.

    :param query: поисковый запрос.
    :param api_key: ключ Tavily Search API (из переменной TAVILY_API_KEY).
    :param max_results: сколько результатов запросить у Tavily.
    :return: список результатов поиска, каждый — словарь с ключами
        "title", "url", "content", "score".
    """
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "query": query,
        "search_depth": "basic",
        "max_results": max_results,
        "include_answer": False,
        "include_raw_content": False,
        "include_images": False,
    }
    response = requests.post(TAVILY_URL, headers=headers, json=payload, timeout=(5, 30))
    response.raise_for_status()
    return response.json()["results"]


def format_search_results(results: list[dict]) -> str:
    """
    Собирает найденные результаты в один текстовый блок для промпта.
    Как и в format_documents() из local_knowledge_base_langchain.py,
    каждый фрагмент сопровождается источником — только здесь источник
    это URL страницы, а не metadata["source"] локального документа.
    """
    return "\n\n".join(f"[Источник: {item['url']}]\n{item['content']}" for item in results)


def answer_question(query: str, api_key: str) -> tuple[str, list[dict]]:
    """
    Ищет актуальную информацию через Tavily и генерирует ответ Ollama на
    её основе. В отличие от local_knowledge_base_raw.py, где отобранные
    документы передаются в функцию уже готовыми, здесь поиск вызывается
    прямо внутри — по сравнению с LangChain-версией это и есть главное
    отличие: там то же самое место в пайплайне занимает отдельно
    выраженная связка `search_tool | format_search_results`.

    :return: кортеж (текст ответа, список найденных результатов —
        второе нужно только для того, чтобы напечатать их в __main__,
        как и score документов в нюансе 1).
    """
    results = search_web(query, api_key)
    context = format_search_results(results)

    system_prompt = (
        "Ты ассистент, отвечающий на вопросы с помощью актуальных данных "
        "из интернета. Отвечай на вопрос пользователя, используя ТОЛЬКО "
        "приведённый ниже контекст. Если ответа в контексте нет, честно "
        "скажи, что не знаешь. Отвечай кратко.\n\n"
        f"Контекст:\n{context}"
    )

    response = ollama.chat(
        model=CHAT_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": query},
        ],
    )
    return response["message"]["content"], results


if __name__ == "__main__":
    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        raise SystemExit(
            "Не задана переменная окружения TAVILY_API_KEY. "
            "Получите бесплатный ключ на https://tavily.com и выполните "
            "export TAVILY_API_KEY=\"ваш_ключ\"."
        )

    # Вопрос намеренно про то, что меняется ежедневно — статичная база
    # знаний из нюанса 1 в принципе не может на него ответить, потому
    # что такого факта нет и не может быть в коде, зафиксированном
    # заранее.
    default_question = "Какая сейчас погода в Москве?"
    question = input("Вопрос [Enter — пример по умолчанию]: ").strip() or default_question

    print(f"\nВопрос: {question}\n")

    answer, results = answer_question(question, api_key)

    print("Найденные результаты (Tavily):")
    for item in results:
        print(f"  {item['score']:.4f}  [{item['url']}] {item['title']}")

    print("\nОтвет:", answer)
