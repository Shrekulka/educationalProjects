"""
open_embeddings_raw.py
-------------------------
Нюанс 3: открытая эмбеддинговая модель вместо API вендора (Ollama в
нюансе 1 — тоже локальный вариант, но это по-прежнему отдельный сервис;
здесь модель загружается один раз с Hugging Face и работает прямо в
процессе Python, без обращения к какому-либо серверу вообще).

Модель intfloat/multilingual-e5-base — из материала курса: неплохое
качество, компактный размер, поддержка русского языка. Разработчики
модели рекомендуют добавлять префиксы "query: " и "passage: " к текстам
запроса и документов соответственно — это часть протокола обучения
модели, без этого качество поиска будет чуть хуже.

Что здесь приходится делать руками:
1. Самим загружать модель через sentence-transformers (без обёртки
   LangChain) и вызывать .encode() для векторизации
2. Самим добавлять префиксы query:/passage: к текстам — модель не
   добавляет их сама
3. Самим считать косинусную близость через numpy

Первый запуск скачает модель (~1 ГБ) с Hugging Face — дальше она
работает полностью локально, повторных загрузок не требуется.

Запуск:
    pip install sentence-transformers numpy
    python 07_rag_basics/open_embeddings_raw.py
"""

import numpy as np
from sentence_transformers import SentenceTransformer


MODEL_NAME = "intfloat/multilingual-e5-base"


def cosine_similarity(vector1: np.ndarray, vector2: np.ndarray) -> float:
    """Косинусная близость двух векторов: 1.0 — совпадают по направлению, 0.0 — ортогональны."""
    return float(
        np.sum(vector1 * vector2) / (np.linalg.norm(vector1) * np.linalg.norm(vector2))
    )


def embed_query(model: SentenceTransformer, text: str) -> np.ndarray:
    """Модель рекомендует префикс 'query: ' для текстов запроса."""
    return model.encode(f"query: {text}")


def embed_passage(model: SentenceTransformer, text: str) -> np.ndarray:
    """И префикс 'passage: ' для текстов документов — это разные роли."""
    return model.encode(f"passage: {text}")


if __name__ == "__main__":
    print(f"Загружаем модель {MODEL_NAME} (при первом запуске — скачивание)...")
    model = SentenceTransformer(MODEL_NAME)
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

    query_vector = embed_query(model, query)
    relevant_vector = embed_passage(model, relevant_doc)
    irrelevant_vector = embed_passage(model, irrelevant_doc)

    relevant_score = cosine_similarity(query_vector, relevant_vector)
    irrelevant_score = cosine_similarity(query_vector, irrelevant_vector)

    print(f"Запрос: {query}\n")
    print("--- С префиксами query:/passage: (рекомендация модели) ---")
    print(f"Score релевантного документа:   {relevant_score:.4f}")
    print(f"Score нерелевантного документа: {irrelevant_score:.4f}")
    print(
        f"Разница: {relevant_score - irrelevant_score:.4f} — "
        "релевантный документ должен иметь заметно более высокий score."
    )

    # Материал курса явно сравнивает результат с префиксами и без них —
    # разработчики модели советуют префиксы именно потому, что они
    # использовались при обучении; ниже показано, что при их отсутствии
    # качество разделения релевантного/нерелевантного документа немного
    # хуже (разница между score меньше).
    query_vector_no_prefix = model.encode(query)
    relevant_vector_no_prefix = model.encode(relevant_doc)
    irrelevant_vector_no_prefix = model.encode(irrelevant_doc)

    relevant_score_no_prefix = cosine_similarity(query_vector_no_prefix, relevant_vector_no_prefix)
    irrelevant_score_no_prefix = cosine_similarity(query_vector_no_prefix, irrelevant_vector_no_prefix)

    print("\n--- БЕЗ префиксов (для сравнения) ---")
    print(f"Score релевантного документа:   {relevant_score_no_prefix:.4f}")
    print(f"Score нерелевантного документа: {irrelevant_score_no_prefix:.4f}")
    print(
        f"Разница: {relevant_score_no_prefix - irrelevant_score_no_prefix:.4f} — "
        "сравните с разницей выше (с префиксами)."
    )
