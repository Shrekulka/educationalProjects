"""
live_web_search_langchain.py
-------------------------------
Та же задача, что и в live_web_search_raw.py, но через LangChain:
вместо ручного requests.post() — готовый тул TavilySearch из пакета
langchain_tavily.

Пакет langchain_tavily — актуальная замена устаревающего
TavilySearchResults из langchain_community (тот же паттерн устаревания,
что и у BM25Retriever в keyword_search_langchain.py: LangChain постепенно
выносит интеграции из langchain_community в отдельные пакеты вендоров).

Ключ можно задать через переменную окружения в терминале
(`export TAVILY_API_KEY=...`) или через файл `.env` рядом со скриптом —
он подхватывается автоматически через python-dotenv.

Запуск:
    pip install langchain-tavily langchain-ollama langchain-core python-dotenv
    export TAVILY_API_KEY="ваш_ключ"          # или .env-файл рядом со скриптом
    ollama pull llama3.2:latest
    python 07_rag_basics/live_web_search_langchain.py
"""

import os

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableParallel, RunnablePassthrough
from langchain_ollama import ChatOllama
from langchain_tavily import TavilySearch

load_dotenv()  # подхватывает переменные из .env, если он есть рядом со скриптом; если файла нет — просто ничего не делает


CHAT_MODEL = "llama3.2:latest"
MAX_RESULTS = 5


def format_search_results(response: dict) -> str:
    """
    TavilySearch.invoke() возвращает не список, а словарь с ключом
    "results" (плюс служебные "query", "response_time" и т.п.) — этот
    формат отличается от list[dict], который отдаёт requests в
    live_web_search_raw.py, поэтому распаковка здесь другая. Как и там,
    каждый фрагмент сопровождается источником (URL).
    """
    return "\n\n".join(
        f"[Источник: {item['url']}]\n{item['content']}" for item in response["results"]
    )


def build_chain():
    """
    Собирает RAG-цепочку с живым веб-поиском вместо retriever'а по
    локальному VectorStore. search_tool | format_search_results занимает
    в пайплайне ровно то же место, что и retriever | format_documents в
    local_knowledge_base_langchain.py и keyword_search_langchain.py —
    TavilySearch, как и любой LangChain Tool, тоже Runnable, поэтому
    встаёт в цепочку через тот же оператор `|`.
    """
    search_tool = TavilySearch(max_results=MAX_RESULTS, search_depth="basic")

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Ты ассистент, отвечающий на вопросы с помощью актуальных данных "
                "из интернета. Отвечай на вопрос пользователя, используя ТОЛЬКО "
                "приведённый контекст. Если ответа в контексте нет, честно скажи, "
                "что не знаешь. Отвечай кратко.\nКонтекст: {context}",
            ),
            ("human", "{question}"),
        ]
    )

    llm = ChatOllama(model=CHAT_MODEL, temperature=0)

    chain = (
        RunnableParallel(
            context=search_tool | format_search_results,
            question=RunnablePassthrough(),
        )
        | prompt
        | llm
        | StrOutputParser()
    )
    return chain, search_tool


if __name__ == "__main__":
    if not os.environ.get("TAVILY_API_KEY"):
        raise SystemExit(
            "Не задана переменная окружения TAVILY_API_KEY. "
            "Получите бесплатный ключ на https://tavily.com и выполните "
            "export TAVILY_API_KEY=\"ваш_ключ\"."
        )

    chain, search_tool = build_chain()

    # Тот же вопрос, что и в raw-версии — статичная база знаний из
    # нюанса 1 в принципе не может на него ответить.
    default_question = "Какая сейчас погода в Москве?"
    question = input("Вопрос [Enter — пример по умолчанию]: ").strip() or default_question

    print(f"\nВопрос: {question}\n")

    # search_tool вызывается отдельно от chain только для того, чтобы
    # напечатать найденные результаты — сама цепочка вызывает тот же
    # тул ещё раз внутри RunnableParallel. Ollama локальная, задержка
    # некритична; чтобы искать один раз, тул нужно было бы вызвать
    # напрямую и передать готовый context в отдельную answer-цепочку —
    # тот же приём, что и build_answer_chain()/build_rag_chain() в
    # local_knowledge_base_langchain.py.
    print("Найденные результаты (Tavily):")
    search_response = search_tool.invoke({"query": question})
    for item in search_response["results"]:
        print(f"  {item['score']:.4f}  [{item['url']}] {item['title']}")

    answer = chain.invoke(question)
    print("\nОтвет:", answer)
