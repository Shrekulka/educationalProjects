"""
manual_react_loop.py
----------------------
Вариант БЕЗ фреймворка: агент, который сам решает, СКОЛЬКО раз подряд
вызвать инструменты, прежде чем дать финальный ответ — а не один раз, как
в проекте 05.

Зачем это нужно: в проекте 05 запрос требовал одновременного вызова
независимых инструментов ("покажи заказы И товары в a42") — оба вызова
были в одном ответе модели. Но что если второй шаг ЗАВИСИТ от результата
первого? Например: "создай новый заказ и добавь в него товар prod_500" —
модель не знает id нового заказа, пока create_order() не выполнится и не
вернёт результат. Значит, нужен ЦИКЛ: вызвать инструмент → показать
результат модели → дать ей решить следующий шаг → повторить.

Это и есть базовая идея ReAct (Reason + Act): модель рассуждает о том, что
делать дальше, видя результаты своих предыдущих действий, а не составляет
весь план заранее.

Что здесь приходится делать руками:
1. Самим писать цикл while/for с вызовом модели на каждой итерации
2. Самим следить за тем, чтобы цикл не был бесконечным (лимит шагов) —
   модель теоретически может зациклиться, повторяя одно и то же действие
3. Самим решать, когда цикл нужно остановить (появился ответ без
   tool_calls — можно завершать)

Запуск:
    pip install ollama
    ollama pull llama3.2:latest
    python 06_agents/manual_react_loop.py
"""

import json
import uuid

import ollama


MODEL_NAME = "llama3.2:latest"
MAX_STEPS = 5  # защита от зацикливания — см. пояснение в конце файла

ORDERS = {
    "a42": ["prod_001", "prod_002"],
    "b61": [],
}
ORDER_IDS = ["a42", "b61"]

DEFAULT_REQUEST = "Создай новый заказ, добавь в него товар prod_500 и покажи, что теперь лежит в этом заказе"


def create_order() -> str:
    order_id = str(uuid.uuid4())[:8]
    ORDERS[order_id] = []
    ORDER_IDS.append(order_id)
    return order_id


def add_item_to_order(order_id: str, item_id: str) -> str:
    if order_id not in ORDERS:
        return f"Заказ {order_id} не найден"
    ORDERS[order_id].append(item_id)
    return f"Товар {item_id} добавлен в заказ {order_id}"


def remove_item_from_order(order_id: str, item_id: str) -> str:
    if order_id not in ORDERS:
        return f"Заказ {order_id} не найден"
    if item_id not in ORDERS[order_id]:
        return f"Товара {item_id} нет в заказе {order_id}"
    ORDERS[order_id].remove(item_id)
    return f"Товар {item_id} удалён из заказа {order_id}"


def get_order_items(order_id: str) -> list:
    return ORDERS.get(order_id, [])


def get_orders() -> list:
    return ORDER_IDS


NAMES_TO_FUNCTIONS = {
    "create_order": create_order,
    "add_item_to_order": add_item_to_order,
    "remove_item_from_order": remove_item_from_order,
    "get_order_items": get_order_items,
    "get_orders": get_orders,
}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_order",
            "description": "Создать новый пустой заказ и получить его идентификатор",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_item_to_order",
            "description": "Добавить товар в существующий заказ",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Идентификатор заказа"},
                    "item_id": {"type": "string", "description": "Идентификатор товара"},
                },
                "required": ["order_id", "item_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remove_item_from_order",
            "description": "Удалить товар из заказа",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Идентификатор заказа"},
                    "item_id": {"type": "string", "description": "Идентификатор товара"},
                },
                "required": ["order_id", "item_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order_items",
            "description": "Получить список товаров в заказе",
            "parameters": {
                "type": "object",
                "properties": {"order_id": {"type": "string", "description": "Идентификатор заказа"}},
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_orders",
            "description": "Получить список всех идентификаторов заказов",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]


def parse_tool_arguments(raw_arguments) -> dict:
    if isinstance(raw_arguments, str):
        return json.loads(raw_arguments)
    return dict(raw_arguments)


def run_agent(user_request: str) -> str:
    messages = [{"role": "user", "content": user_request}]

    for step in range(1, MAX_STEPS + 1):
        response = ollama.chat(model=MODEL_NAME, messages=messages, tools=TOOLS)
        message = response["message"]
        messages.append(message)

        tool_calls = message.get("tool_calls")
        if not tool_calls:
            # Модель дала финальный ответ, не запросив больше инструментов —
            # цикл рассуждений завершён, можно вернуть результат пользователю.
            print(f"[шаг {step}] Модель дала финальный ответ, инструменты больше не нужны")
            return message["content"]

        print(f"[шаг {step}] Модель запросила {len(tool_calls)} инструмент(а/ов)")
        for tool_call in tool_calls:
            function_name = tool_call["function"]["name"]
            function_args = parse_tool_arguments(tool_call["function"]["arguments"])
            function_result = NAMES_TO_FUNCTIONS[function_name](**function_args)
            print(f"         → {function_name}({function_args}) = {function_result}")

            messages.append(
                {
                    "role": "tool",
                    "content": str(function_result),
                    "name": function_name,
                }
            )
        # Цикл переходит на следующую итерацию: модель увидит результаты
        # только что выполненных инструментов и решит, что делать дальше —
        # это и есть ключевое отличие от проекта 05, где был только один
        # раунд вызова инструментов.

    # Ограничитель шагов сработал — без него модель теоретически могла бы
    # повторять один и тот же вызов бесконечно (в материале курса это
    # прямо называется одним из рисков LLM-агентов).
    return "Не удалось завершить задачу за отведённое число шагов — возможно, агент зациклился."


if __name__ == "__main__":
    request = input("Запрос [Enter — пример по умолчанию]: ").strip() or DEFAULT_REQUEST
    print(f"\nЗапрос: {request}\n")

    answer = run_agent(request)

    print("\nОтвет агента:", answer)
    print("Текущее состояние заказов:", dict(ORDERS))