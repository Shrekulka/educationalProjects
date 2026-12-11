"""
open_embeddings_langchain.py
-------------------------------
Та же открытая модель, что и в open_embeddings_raw.py, но через
langchain_huggingface.HuggingFaceEmbeddings.

Важное отличие от local_knowledge_base_langchain.py: там Embeddings был
спрятан внутри VectorStore.from_documents() — вы ни разу не видели
вектор напрямую. Здесь методы embed_query() и embed_documents()
вызываются НАПРЯМУЮ, как в материале курса до введения VectorStore —
это тот же уровень абстракции, что и в raw-версии, просто вызов метода
вместо .encode(). HuggingFaceEmbeddings НЕ добавляет префиксы
query:/passage: автоматически ни для одной модели (в отличие от того,
что можно предположить) — у класса есть только encode_kwargs для
sentence-transformers, а не подстановка текста по имени модели, поэтому
префиксы ниже добавлены вручную, как и в open_embeddings_raw.py.

Кроме того, в конце файла собрана ПОЛНАЯ RAG-цепочка, где эмбеддинги
считает открытая модель Hugging Face, а ответ генерирует Ollama — прямое
доказательство того, что эти два компонента независимы (ответ на вопрос
из комментариев к материалу курса: "обязательно ли модель для генерации
и модель для эмбеддингов должны быть одна и та же?" — нет, LLM никогда
не видит сами векторы, только найденный по ним текст).

Запуск:
    pip install langchain-huggingface sentence-transformers numpy
    python 07_rag_basics/open_embeddings_langchain.py
"""

import numpy as np
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableParallel, RunnablePassthrough
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_huggingface.embeddings import HuggingFaceEmbeddings
from langchain_ollama import ChatOllama


MODEL_NAME = "intfloat/multilingual-e5-base"
CHAT_MODEL = "llama3.2:latest"

# Та же база знаний, что и в local_knowledge_base_*.py — используется
# ниже, чтобы доказать независимость эмбеддингов и модели генерации на
# знакомых данных, а не на новом примере.
KNOWLEDGE_BASE = [
    Document(page_content="Политика возврата товара. Вернуть товар можно в течение 14 дней с момента получения, если он не был в употреблении и сохранена оригинальная упаковка."),
    Document(page_content="Гарантия на электронику. На наушники, смартфоны и ноутбуки действует гарантия производителя сроком 1 год с момента покупки."),
    Document(page_content="Гарантия на бытовую технику. На холодильники, стиральные машины и другую крупную бытовую технику гарантия составляет 2 года."),
]


def cosine_similarity(vector1: np.ndarray, vector2: np.ndarray) -> float:
    """Косинусная близость двух векторов: 1.0 — совпадают по направлению, 0.0 — ортогональны."""
    return float(
        np.sum(vector1 * vector2) / (np.linalg.norm(vector1) * np.linalg.norm(vector2))
    )


def build_cross_vendor_chain(embeddings: HuggingFaceEmbeddings):
    """
    Прямое доказательство ответа на вопрос из комментариев к материалу
    курса: "обязательно ли модель для генерации и модель для эмбеддингов
    должны быть одна и та же?" — Нет. Здесь эмбеддинги считает открытая
    модель с Hugging Face, а финальный ответ генерирует Ollama —
    два независимых компонента разных вендоров в одной цепочке.

    Это работает потому, что векторы нужны ТОЛЬКО для поиска — сам текст
    найденного документа (а не его вектор) передаётся в LLM. LLM никогда
    не видит эмбеддинги напрямую, поэтому ей всё равно, какая модель их
    считала.
    """
    vectorstore = InMemoryVectorStore.from_documents(KNOWLEDGE_BASE, embedding=embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": 1})

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Ответь на вопрос клиента, используя ТОЛЬКО контекст. "
                "Отвечай кратко.\nКонтекст: {context}",
            ),
            ("human", "{question}"),
        ]
    )
    llm = ChatOllama(model=CHAT_MODEL, temperature=0)

    def format_documents(documents: list[Document]) -> str:
        """Склеивает найденные документы в один текстовый блок для промпта (без metadata — здесь у документов только page_content)."""
        return "\n\n".join(doc.page_content for doc in documents)

    chain = (
        RunnableParallel(context=retriever | format_documents, question=RunnablePassthrough())
        | prompt
        | llm
        | StrOutputParser()
    )
    return chain


if __name__ == "__main__":
    print(f"Загружаем модель {MODEL_NAME} (при первом запуске — скачивание)...")
    embeddings = HuggingFaceEmbeddings(model_name=MODEL_NAME)
    print("Модель загружена.\n")

    query = "Что такое большая языковая модель?"

    relevant_doc = (
        "Большая языковая модель — это языковая модель, состоящая из "
        "нейронной сети со множеством параметров (обычно миллиарды "
        "весовых коэффициентов и более), обученной на большом количестве "
        "неразмеченного текста с использованием обучения без учителя."
    )
    irrelevant_doc = (
        "Задачи сокращения размерности. Исходная информация представляется "
        "в виде признаковых описаний, причём число признаков может быть "
        "достаточно большим. Задача состоит в том, чтобы представить эти "
        "данные в пространстве меньшей размерности, минимизировав потери "
        "информации."
    )

    # embed_query — для одного текста запроса.
    query_vector = np.array(embeddings.embed_query(f"query: {query}"))

    # embed_documents — сразу для нескольких текстов документов за один
    # вызов, а не по одному, как в raw-версии.
    document_vectors = embeddings.embed_documents(
        [f"passage: {relevant_doc}", f"passage: {irrelevant_doc}"]
    )

    relevant_score = cosine_similarity(query_vector, np.array(document_vectors[0]))
    irrelevant_score = cosine_similarity(query_vector, np.array(document_vectors[1]))

    print(f"Запрос: {query}\n")
    print("--- С префиксами query:/passage: (рекомендация модели) ---")
    print(f"Score релевантного документа:   {relevant_score:.4f}")
    print(f"Score нерелевантного документа: {irrelevant_score:.4f}")
    print(
        f"Разница: {relevant_score - irrelevant_score:.4f} — "
        "релевантный документ должен иметь заметно более высокий score."
    )

    # Сравнение с вариантом без префиксов — тот же принцип, что и в
    # open_embeddings_raw.py.
    query_vector_no_prefix = np.array(embeddings.embed_query(query))
    document_vectors_no_prefix = embeddings.embed_documents([relevant_doc, irrelevant_doc])

    relevant_score_no_prefix = cosine_similarity(query_vector_no_prefix, np.array(document_vectors_no_prefix[0]))
    irrelevant_score_no_prefix = cosine_similarity(query_vector_no_prefix, np.array(document_vectors_no_prefix[1]))

    print("\n--- БЕЗ префиксов (для сравнения) ---")
    print(f"Score релевантного документа:   {relevant_score_no_prefix:.4f}")
    print(f"Score нерелевантного документа: {irrelevant_score_no_prefix:.4f}")
    print(
        f"Разница: {relevant_score_no_prefix - irrelevant_score_no_prefix:.4f} — "
        "сравните с разницей выше (с префиксами)."
    )

    print("\n--- Полная RAG-цепочка: эмбеддинги Hugging Face + генерация Ollama ---")
    cross_vendor_question = "Сколько действует гарантия на бытовую технику?"
    chain = build_cross_vendor_chain(embeddings)
    answer = chain.invoke(cross_vendor_question)
    print(f"Вопрос: {cross_vendor_question}")
    print(f"Ответ: {answer}")
    print(
        "\n(эмбеддинги посчитаны моделью с Hugging Face, а ответ "
        "сгенерирован через Ollama — разные вендоры в одной цепочке)"
    )