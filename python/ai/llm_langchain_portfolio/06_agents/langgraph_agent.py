"""
langgraph_agent.py
---------------------
Тот же многошаговый агент, что и в manual_react_loop.py, но собранный как
граф в LangGraph — библиотеке, которую разработчики LangChain создали
специально для агентных систем, на смену устаревающему AgentExecutor
(см. пояснение в README проекта).

Идея та же: llm решает, вызвать ли инструмент → tools выполняет вызов(ы) →
результат возвращается в llm → цикл повторяется, пока llm не даст
финальный ответ без tool_calls. Разница в том, что здесь этот цикл не
написан вручную через for/while — он описан декларативно как граф с
узлами и условным ребром, а LangGraph сам управляет переходами между ними.

Запуск:
    pip install langgraph langchain-ollama langchain-core pydantic
    ollama pull llama3.2:latest
    python 06_agents/langgraph_agent.py
"""

import uuid
from typing import Annotated, Sequence, Literal

from typing_extensions import TypedDict
from pydantic import Field
from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from langchain_ollama import ChatOllama
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages


MODEL_NAME = "llama3.2:latest"
MAX_STEPS = 5  # тот же лимит, что и в manual_react_loop.py, но здесь он
# проверяется внутри условного ребра, а не в ручном цикле for

ORDERS = {
    "a42": ["prod_001", "prod_002"],
    "b61": [],
}
ORDER_IDS = ["a42", "b61"]

DEFAULT_REQUEST = "Создай новый заказ, добавь в него товар prod_500 и покажи, что теперь лежит в этом заказе"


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
TOOLS_BY_NAME = {t.name: t for t in TOOLS}


class AgentState(TypedDict):
    """
    Состояние графа. Annotated[..., add_messages] — это "синтаксический
    сахар": когда узел возвращает {"messages": [новое_сообщение]},
    LangGraph не заменяет список messages целиком, а ДОБАВЛЯЕТ новое
    сообщение в конец — аналог messages.append(...) из ручной версии,
    но без необходимости писать это самому в каждом узле.
    """
    messages: Annotated[Sequence[BaseMessage], add_messages]
    number_of_steps: int


def call_model(state: AgentState, config: RunnableConfig) -> dict:
    """
    Узел, эквивалентный началу каждой итерации цикла в
    manual_react_loop.py: вызываем модель с привязанными инструментами и
    полной историей сообщений.
    """
    llm = ChatOllama(model=MODEL_NAME, temperature=0).bind_tools(TOOLS)
    response = llm.invoke(state["messages"], config)
    return {"messages": [response], "number_of_steps": state["number_of_steps"] + 1}


def call_tool(state: AgentState) -> dict:
    """
    Узел, эквивалентный внутреннему for-циклу по tool_calls в
    manual_react_loop.py — но здесь не нужно вручную парсить JSON
    аргументов и вручную собирать словарь с ролью "tool": .invoke(tool_call)
    и ToolMessage делают это сами.
    """
    outputs = []
    for tool_call in state["messages"][-1].tool_calls:
        tool_result = TOOLS_BY_NAME[tool_call["name"]].invoke(tool_call["args"])
        outputs.append(
            ToolMessage(content=str(tool_result), name=tool_call["name"], tool_call_id=tool_call["id"])
        )
    return {"messages": outputs, "number_of_steps": state["number_of_steps"] + 1}


def should_continue(state: AgentState) -> Literal["continue", "end"]:
    """
    Условное ребро — эквивалент проверки `if not tool_calls: return ...`
    в ручной версии, плюс проверка лимита шагов (в ручной версии это была
    граница цикла for в run_agent).
    """
    if state["number_of_steps"] >= MAX_STEPS:
        return "end"
    last_message = state["messages"][-1]
    if not last_message.tool_calls:
        return "end"
    return "continue"


builder = StateGraph(AgentState)
builder.add_node("llm", call_model)
builder.add_node("tools", call_tool)

builder.add_edge(START, "llm")
builder.add_conditional_edges("llm", should_continue, {"continue": "tools", "end": END})
builder.add_edge("tools", "llm")

graph = builder.compile()


if __name__ == "__main__":
    request = input("Запрос [Enter — пример по умолчанию]: ").strip() or DEFAULT_REQUEST
    print(f"\nЗапрос: {request}\n")

    inputs = {"messages": [HumanMessage(content=request)], "number_of_steps": 0}
    final_state = graph.invoke(inputs)

    for message in final_state["messages"]:
        message.pretty_print()
        print("=" * 60)

    print("\nТекущее состояние заказов:", dict(ORDERS))