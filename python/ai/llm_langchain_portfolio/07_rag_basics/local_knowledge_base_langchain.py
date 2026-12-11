"""
local_knowledge_base_langchain.py
------------------------------------
Та же задача, что и в local_knowledge_base_raw.py, но через компоненты
LangChain: Document, OllamaEmbeddings, InMemoryVectorStore, Retriever.

Запуск:
    pip install langchain-ollama langchain-core numpy
    ollama pull llama3.2:latest
    ollama pull nomic-embed-text
    python 07_rag_basics/local_knowledge_base_langchain.py
"""

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable, RunnableLambda, RunnableParallel, RunnablePassthrough
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import ChatOllama, OllamaEmbeddings


CHAT_MODEL = "llama3.2:latest"
EMBED_MODEL = "nomic-embed-text"
TOP_K = 2

# Та же расширенная база из 8 документов, что и в raw-версии — включая
# две пары похожих по теме документов (гарантия, контакты), чтобы
# retrieval реально приходилось выбирать нужный.
KNOWLEDGE_BASE = [
    Document(
        page_content=(
            "Политика возврата товара. Вернуть товар можно в течение 14 дней "
            "с момента получения, если он не был в употреблении и сохранена "
            "оригинальная упаковка. Деньги возвращаются на карту в течение "
            "5-7 рабочих дней после проверки товара на складе."
        ),
        metadata={"source": "policy/returns.md"},
    ),
    Document(
        page_content=(
            "Условия доставки. Курьерская доставка по крупным городам "
            "занимает 1-3 рабочих дня, в регионы — 3-7 рабочих дней. "
            "Доставка бесплатна при заказе от 3000 рублей."
        ),
        metadata={"source": "policy/delivery.md"},
    ),
    Document(
        page_content=(
            "Гарантия на электронику. На наушники, смартфоны и ноутбуки "
            "действует гарантия производителя сроком 1 год с момента "
            "покупки. При заводском браке в течение 14 дней товар меняют "
            "без экспертизы."
        ),
        metadata={"source": "policy/warranty_electronics.md"},
    ),
    Document(
        page_content=(
            "Гарантия на бытовую технику. На холодильники, стиральные "
            "машины и другую крупную бытовую технику гарантия составляет "
            "2 года. Ремонт выполняется только в сертифицированных "
            "сервисных центрах производителя."
        ),
        metadata={"source": "policy/warranty_appliances.md"},
    ),
    Document(
        page_content=(
            "Способы оплаты. Принимаются карты Visa, Mastercard, МИР, а "
            "также оплата через СБП. Рассрочка на 3-6 месяцев доступна "
            "для заказов от 10 000 рублей."
        ),
        metadata={"source": "policy/payment.md"},
    ),
    Document(
        page_content=(
            "Программа лояльности. За каждую покупку начисляются баллы в "
            "размере 3% от суммы чека. Баллами можно оплатить до 30% "
            "стоимости следующего заказа. Баллы сгорают через 12 месяцев "
            "после начисления."
        ),
        metadata={"source": "policy/loyalty.md"},
    ),
    Document(
        page_content=(
            "Контакты службы поддержки. Написать в чат поддержки можно "
            "через личный кабинет на сайте, круглосуточно. Телефон "
            "горячей линии 8-800-000-00-00 работает с 9:00 до 21:00 по "
            "московскому времени."
        ),
        metadata={"source": "info/contacts.md"},
    ),
    Document(
        page_content=(
            "О компании. Магазин основан в 2015 году и специализируется "
            "на продаже электроники и бытовой техники. Собственная сеть "
            "складов расположена в 12 регионах России."
        ),
        metadata={"source": "info/about.md"},
    ),
]


class PrefixedOllamaEmbeddings(Embeddings):
    """
    Обёртка вокруг OllamaEmbeddings, добавляющая префиксы задачи,
    которых требует nomic-embed-text ('search_document: ' для текстов
    базы знаний, 'search_query: ' для текста вопроса).

    В отличие от HuggingFaceEmbeddings в нюансе 3 (которая умеет сама
    добавлять префиксы, если модель их ожидает), OllamaEmbeddings этого
    не делает — префикс нужно подставлять вручную поверх стандартной
    обёртки, иначе ранжирование заметно хуже (тот же эффект, что и в
    raw-версии без префиксов).
    """

    def __init__(self, embeddings: OllamaEmbeddings) -> None:
        """Оборачивает уже созданный OllamaEmbeddings — сам ничего не подключает."""
        self._embeddings = embeddings

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Эмбеддинг списка документов с префиксом 'search_document: '."""
        return self._embeddings.embed_documents([f"search_document: {text}" for text in texts])

    def embed_query(self, text: str) -> list[float]:
        """Эмбеддинг текста запроса с префиксом 'search_query: '."""
        return self._embeddings.embed_query(f"search_query: {text}")


class ScoredInMemoryVectorStore(InMemoryVectorStore):
    """
    InMemoryVectorStore не определяет функцию нормализации score
    (`_select_relevance_score_fn`) по умолчанию — базовый класс
    VectorStore в этом случае поднимает NotImplementedError, и
    `as_retriever(search_type="similarity_score_threshold")` падает.

    Здесь используется косинусная близость (та же метрика, что и в
    similarity_search_with_score), поэтому в качестве "функции
    релевантности" достаточно тождественной функции — сами значения
    score уже пригодны для сравнения с порогом.
    """

    def _select_relevance_score_fn(self):
        """Тождественная функция релевантности — подробности см. в docstring класса выше."""
        return lambda score: score


def format_documents(documents: list[Document]) -> str:
    """
    Включаем metadata["source"] прямо в текст контекста — это то, чего
    физически нет в raw-версии (там документы — просто строки без
    метаданных). Материал курса называет это "хорошим тоном": указание
    ссылок на исходные материалы повышает доверие к ответу.
    """
    return "\n\n".join(f"[Источник: {doc.metadata['source']}]\n{doc.page_content}" for doc in documents)


def build_answer_chain(llm: ChatOllama) -> Runnable:
    """
    LLM-часть цепочки без ретривера: принимает на вход уже готовый
    список документов (Document) и вопрос, сама поиском не занимается.

    Нужна отдельно от build_rag_chain(), чтобы можно было передать
    документы, уже полученные ОДНИМ вызовом vectorstore (например,
    vectorstore.similarity_search_with_score() — см. __main__ ниже), и
    не заставлять retriever внутри цепочки заново считать embed_query
    для того же самого вопроса.
    """
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Ты ассистент поддержки интернет-магазина. Отвечай на вопрос клиента, "
                "используя ТОЛЬКО приведённый контекст. Если ответа в контексте нет, "
                "честно скажи, что не знаешь. В конце ответа укажи источник в квадратных "
                "скобках. Отвечай кратко.\nКонтекст: {context}",
            ),
            ("human", "{question}"),
        ]
    )
    return (
        RunnableLambda(
            lambda inputs: {"context": format_documents(inputs["documents"]), "question": inputs["question"]}
        )
        | prompt
        | llm
        | StrOutputParser()
    )


def build_rag_chain():
    """
    Собирает полную RAG-цепочку "из коробки": эмбеддинги с префиксами
    задачи → InMemoryVectorStore с рабочей функцией релевантности →
    retriever → answer-цепочка. Пригодна для самостоятельного вызова
    chain.invoke(question) одной строкой — ретривер сам получает
    документы по вопросу, ничего заранее отбирать не нужно.

    Возвращает также retriever, vectorstore и answer_chain отдельно:
    retriever — для demonstrate_search_variants(), vectorstore — для
    similarity_search_with_score() в __main__, answer_chain — чтобы
    __main__ мог сгенерировать ответ по уже отобранным документам, не
    гоняя retriever внутри chain повторно.
    """
    embeddings = PrefixedOllamaEmbeddings(OllamaEmbeddings(model=EMBED_MODEL))
    vectorstore = ScoredInMemoryVectorStore.from_documents(KNOWLEDGE_BASE, embedding=embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": TOP_K})
    llm = ChatOllama(model=CHAT_MODEL, temperature=0)

    answer_chain = build_answer_chain(llm)
    chain = RunnableParallel(documents=retriever, question=RunnablePassthrough()) | answer_chain
    return chain, retriever, vectorstore, answer_chain


def demonstrate_search_variants(vectorstore, query: str) -> None:
    """
    Материал курса даёт 4 варианта настройки поиска через search_kwargs —
    ни один не работает "лучше" остальных абсолютно, каждый решает свою
    задачу. Здесь показаны все четыре на одном и том же запросе.
    """
    print("\n--- Варианты настройки поиска (search_kwargs) ---")

    # 1. Вернуть только один наиболее похожий документ
    retriever_top1 = vectorstore.as_retriever(search_kwargs={"k": 1})
    print("\n1) k=1 — только самый похожий документ:")
    for doc in retriever_top1.invoke(query):
        print(f"   - {doc.page_content[:60]}...")

    # 2. MMR — вернуть несколько РАЗНООБРАЗНЫХ документов, а не просто
    # топ-N самых похожих между собой (полезно, если топовые документы
    # почти дублируют друг друга по смыслу)
    retriever_mmr = vectorstore.as_retriever(
        search_type="mmr", search_kwargs={"k": 3, "lambda_mult": 0.25}
    )
    print("\n2) search_type='mmr' — до 3 разнообразных документов:")
    for doc in retriever_mmr.invoke(query):
        print(f"   - {doc.page_content[:60]}...")

    # 3. Порог похожести — вернуть ТОЛЬКО документы с score выше порога,
    # даже если их окажется меньше или больше, чем ожидалось. Работает
    # только благодаря ScoredInMemoryVectorStore выше — на обычном
    # InMemoryVectorStore эта строка падает с NotImplementedError.
    retriever_threshold = vectorstore.as_retriever(
        search_type="similarity_score_threshold", search_kwargs={"score_threshold": 0.5}
    )
    print("\n3) score_threshold=0.5 — только документы выше порога похожести:")
    matched = retriever_threshold.invoke(query)
    if matched:
        for doc in matched:
            print(f"   - {doc.page_content[:60]}...")
    else:
        print("   (документов с score выше порога не найдено)")

    # 4. Фильтр по метаданным — искать только среди документов с нужным
    # значением конкретного поля (например, только политики, а не "о компании").
    # ВАЖНО: у InMemoryVectorStore filter — это функция-предикат
    # Callable[[Document], bool], а НЕ словарь метаданных, как принято у
    # некоторых других векторных хранилищ (Chroma, Pinecone и т.п.) —
    # внутри InMemoryVectorStore буквально вызывает filter(document),
    # поэтому словарь здесь предсказуемо ломается с 'dict' object is not callable.
    retriever_filtered = vectorstore.as_retriever(
        search_kwargs={
            "k": 2,
            "filter": lambda doc: doc.metadata["source"] == "policy/warranty_electronics.md",
        }
    )
    print("\n4) filter по metadata['source'] — искать только в одном конкретном документе:")
    for doc in retriever_filtered.invoke(query):
        print(f"   - {doc.page_content[:60]}...")


if __name__ == "__main__":
    print("Строим векторное хранилище (считаем эмбеддинги документов)...")
    chain, retriever, vectorstore, answer_chain = build_rag_chain()
    print(f"Готово: {len(KNOWLEDGE_BASE)} документов проиндексировано.\n")

    default_question = "Сколько действует гарантия на беспроводные наушники?"
    question = input("Вопрос [Enter — пример по умолчанию]: ").strip() or default_question

    print(f"\nВопрос: {question}\n")

    # embed_query вызывается здесь ОДИН раз: similarity_search_with_score
    # даёт сразу и полный список score для вывода, и документы для ответа —
    # answer_chain (в отличие от chain) принимает готовые документы и сама
    # retriever не запускает, поэтому вопрос второй раз не эмбеддится.
    scored_documents = vectorstore.similarity_search_with_score(question, k=len(KNOWLEDGE_BASE))
    top_docs = [doc for doc, _score in scored_documents[:TOP_K]]

    print("Score всех документов (по убыванию релевантности):")
    for doc, score in scored_documents:
        print(f"  {score:.4f}  [{doc.metadata['source']}] {doc.page_content[:50]}...")

    answer = answer_chain.invoke({"documents": top_docs, "question": question})
    print("\nОтвет:", answer)

    # chain (с полноценным retriever внутри) остаётся пригодной для
    # самостоятельного использования одной строкой — chain.invoke(question) —
    # когда список score заранее не нужен, см. docstring build_rag_chain().

    demonstrate_search_variants(vectorstore, question)