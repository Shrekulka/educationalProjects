"""
langchain_tools.py
---------------------
Та же задача — ассистент для управления заказами — но через LangChain:
декоратор @tool вместо ручных JSON-схем, bind_tools вместо ручной
передачи параметра tools, ToolMessage вместо ручного словаря с ролью
"tool".

Сравните с raw_ollama_tools.py: там 5 функций потребовали ~50 строк
вручную написанных JSON-схем. Здесь схема генерируется автоматически из
сигнатуры функции, типов аргументов и Field(description=...).

Запуск:
    pip install langchain-ollama langchain-core pydantic
    ollama pull llama3.2:latest
    python 05_tool_calling/langchain_tools.py
"""

import uuid

from pydantic import Field
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
from langchain_ollama import ChatOllama


MODEL_NAME = "llama3.2:latest"

ORDERS = {
    "a42": ["prod_001", "prod_002"],
    "b61": [],
}
ORDER_IDS = ["a42", "b61"]

DEFAULT_REQUEST = "Покажи список всех заказов и что лежит в заказе a42"


# Декоратор @tool сам вытаскивает описание инструмента из docstring, а
# описание каждого параметра — из Field(description=...). Ни одной
# строчки JSON-схемы писать не пришлось — сравните с TOOLS в
# raw_ollama_tools.py.

@tool
def create_order() -> str:
    """Создать новый пустой заказ и получить его идентификатор"""
    order_id = str(uuid.uuid4())[:8]
    ORDERS[order_id] = []
    ORDER_IDS.append(order_id)
    return order_id


@tool
def add_item_to_order(
    order_id: str = Field(description="Идентификатор заказа"),
    item_id: str = Field(description="Идентификатор товара"),
) -> str:
    """Добавить товар в существующий заказ"""
    if order_id not in ORDERS:
        return f"Заказ {order_id} не найден"
    ORDERS[order_id].append(item_id)
    return f"Товар {item_id} добавлен в заказ {order_id}"


@tool
def remove_item_from_order(
    order_id: str = Field(description="Идентификатор заказа"),
    item_id: str = Field(description="Идентификатор товара"),
) -> str:
    """Удалить товар из заказа"""
    if order_id not in ORDERS:
        return f"Заказ {order_id} не найден"
    if item_id not in ORDERS[order_id]:
        return f"Товара {item_id} нет в заказе {order_id}"
    ORDERS[order_id].remove(item_id)
    return f"Товар {item_id} удалён из заказа {order_id}"


@tool
def get_order_items(order_id: str = Field(description="Идентификатор заказа")) -> list:
    """Получить список товаров в заказе"""
    return ORDERS.get(order_id, [])


@tool
def get_orders() -> list:
    """Получить список всех идентификаторов заказов"""
    return ORDER_IDS


TOOLS = [create_order, add_item_to_order, remove_item_from_order, get_order_items, get_orders]
# Словарь всё ещё нужен — чтобы находить инструмент по имени, которое
# вернёт модель (см. цикл ниже), но сами схемы уже не пишем руками.
TOOLS_BY_NAME = {t.name: t for t in TOOLS}


def run_assistant(llm: ChatOllama, user_request: str) -> str:
    llm_with_tools = llm.bind_tools(TOOLS)

    ai_message = llm_with_tools.invoke([HumanMessage(content=user_request)])

    if not ai_message.tool_calls:
        # Модель решила, что инструменты не нужны, и сразу ответила текстом.
        return ai_message.content

    # Модель может запросить вызов НЕСКОЛЬКИХ инструментов за один ответ.
    # tool.invoke(tool_call) сам достаёт нужные аргументы из tool_call и
    # возвращает готовый ToolMessage — не нужно вручную парсить JSON
    # аргументов и вручную собирать словарь с ролью "tool".
    tool_messages = []
    for tool_call in ai_message.tool_calls:
        matched_tool = TOOLS_BY_NAME[tool_call["name"]]
        tool_message = matched_tool.invoke(tool_call)
        tool_messages.append(tool_message)

    # Второй вызов модели — с исходным вопросом, ответом модели (с
    # запросом инструментов) и результатами всех инструментов в истории.
    final_message = llm_with_tools.invoke(
        [HumanMessage(content=user_request), ai_message, *tool_messages]
    )
    return final_message.content


if __name__ == "__main__":
    request = input("Запрос [Enter — пример по умолчанию]: ").strip() or DEFAULT_REQUEST
    print(f"\nЗапрос: {request}\n")

    llm = ChatOllama(model=MODEL_NAME, temperature=0)
    answer = run_assistant(llm, request)
    print("Ответ ассистента:", answer)

    print("\nТекущее состояние заказов:", ORDERS)