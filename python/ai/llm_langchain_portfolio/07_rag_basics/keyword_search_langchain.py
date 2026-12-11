"""
keyword_search_langchain.py
------------------------------
Тот же BM25-поиск, что и в keyword_search_raw.py, но через
langchain_community.retrievers.BM25Retriever — обёртку над той же
библиотекой rank_bm25.

Примечание про актуальность пакета: на момент написания BM25Retriever
живёт в langchain_community, который сам постепенно выводится из
активной поддержки (см. предупреждение при импорте) — как и AgentExecutor
в проекте 06, это часть общей тенденции LangChain выносить компоненты в
отдельные пакеты. Альтернативного отдельного пакета для BM25 пока нет,
поэтому используется то, что есть — это нормальная ситуация в быстро
меняющемся фреймворке.

Запуск:
    pip install langchain-community langchain-ollama langchain-core
    ollama pull llama3.2:latest
    python 07_rag_basics/keyword_search_langchain.py
"""

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableParallel, RunnablePassthrough
from langchain_community.retrievers import BM25Retriever
from langchain_ollama import ChatOllama


CHAT_MODEL = "llama3.2:latest"
TOP_K = 2

KNOWLEDGE_BASE = [
    Document(page_content="Политика возврата товара. Вернуть товар можно в течение 14 дней с момента получения, если он не был в употреблении и сохранена оригинальная упаковка."),
    Document(page_content="Условия доставки. Курьерская доставка по крупным городам занимает 1-3 рабочих дня, в регионы — 3-7 рабочих дней."),
    Document(page_content="Гарантия на электронику. На наушники, смартфоны и ноутбуки действует гарантия производителя сроком 1 год с момента покупки."),
    Document(page_content="Гарантия на бытовую технику. На холодильники, стиральные машины и другую крупную бытовую технику гарантия составляет 2 года."),
    Document(page_content="Способы оплаты. Принимаются карты Visa, Mastercard, МИР, а также оплата через СБП."),
    Document(page_content="Программа лояльности. За каждую покупку начисляются баллы в размере 3% от суммы чека."),
    Document(page_content="Контакты службы поддержки. Написать в чат поддержки можно через личный кабинет на сайте, круглосуточно."),
    Document(page_content="О компании. Магазин основан в 2015 году и специализируется на продаже электроники и бытовой техники."),
]


def format_documents(documents: list[Document]) -> str:
    """Склеивает найденные документы в один текстовый блок для промпта (без metadata — здесь у документов только page_content)."""
    return "\n\n".join(doc.page_content for doc in documents)


def build_chain():
    """
    Собирает цепочку "BM25Retriever → промпт → LLM". BM25Retriever.from_documents
    сам строит индекс внутри себя — не нужно вручную токенизировать
    документы и строить BM25Okapi-индекс, как в raw-версии.
    """
    retriever = BM25Retriever.from_documents(KNOWLEDGE_BASE, k=TOP_K)

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Ты ассистент поддержки интернет-магазина. Отвечай на вопрос клиента, "
                "используя ТОЛЬКО приведённый контекст. Если ответа в контексте нет, "
                "честно скажи, что не знаешь.\nКонтекст: {context}",
            ),
            ("human", "{question}"),
        ]
    )

    llm = ChatOllama(model=CHAT_MODEL, temperature=0)

    # Та же самая LCEL-конструкция, что и с векторным Retriever в
    # local_knowledge_base_langchain.py — BM25Retriever тоже Runnable,
    # его можно поставить на то же самое место в цепочке.
    chain = (
        RunnableParallel(context=retriever | format_documents, question=RunnablePassthrough())
        | prompt
        | llm
        | StrOutputParser()
    )
    return chain, retriever


if __name__ == "__main__":
    chain, retriever = build_chain()

    print("=== Запрос №1: слова совпадают дословно с документом ===")
    query_1 = "Сколько действует гарантия на электронику?"
    print(f"Вопрос: {query_1}")
    for doc in retriever.invoke(query_1):
        print(f"  - {doc.page_content[:60]}...")

    print("\n=== Запрос №2: та же суть, но словами-синонимами ===")
    query_2 = "Могу ли я поменять сломавшийся товар?"
    print(f"Вопрос: {query_2}")
    for doc in retriever.invoke(query_2):
        print(f"  - {doc.page_content[:60]}...")

    print("\n=== Финальный ответ (по запросу №1) ===")
    print(chain.invoke(query_1))