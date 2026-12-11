"""
raw_ollama_tools.py
---------------------
Вариант БЕЗ фреймворка: даём модели возможность вызывать реальные Python-
функции для управления заказами, используя нативную поддержку tool calling
в библиотеке `ollama` (аналогично тому, что в материале курса показано на
примере библиотеки `mistralai` — здесь тот же принцип, но без облачного
API-ключа, только локальная Ollama).

Что здесь приходится делать руками:
1. Самим писать JSON-схему каждого инструмента (имя, описание, параметры)
2. Самим проверять, вернула ли модель tool_calls, и если да — самим
   находить нужную функцию по имени и вызывать её с аргументами
3. Самим оборачивать результат работы функции в сообщение с ролью "tool"
   и вручную формировать список сообщений для второго (финального) вызова
4. Самим обрабатывать случай, когда модель просит вызвать НЕСКОЛЬКО
   инструментов за один ответ (цикл по tool_calls)

Домен: тот же набор инструментов управления заказами, что в задании курса
— create_order, add_item_to_order, remove_item_from_order, get_order_items,
get_orders. Это продолжение проекта 04: там мы извлекали order_id из
текста клиента, здесь — вызываем реальные функции по этим данным.

Запуск:
    pip install ollama
    ollama pull llama3.2:latest
    python 05_tool_calling/raw_ollama_tools.py
"""

import json

import ollama


MODEL_NAME = "llama3.2:latest"

# Предзаполненное состояние — чтобы демонстрационные запросы имели смысл
# сразу при запуске, без необходимости сначала создавать заказ вручную.
ORDERS = {
    "a42": ["prod_001", "prod_002"],
    "b61": [],
}
ORDER_IDS = ["a42", "b61"]

DEFAULT_REQUEST = "Покажи список всех заказов и что лежит в заказе a42"


def create_order() -> str:
    """Создаёт пустой заказ, возвращает его идентификатор."""
    import uuid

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


# Словарь для вызова функций по имени, которое вернёт модель — без него
# пришлось бы писать длинную цепочку if/elif на каждый инструмент.
NAMES_TO_FUNCTIONS = {
    "create_order": create_order,
    "add_item_to_order": add_item_to_order,
    "remove_item_from_order": remove_item_from_order,
    "get_order_items": get_order_items,
    "get_orders": get_orders,
}

# Схемы инструментов — вручную описанный формат, который поймёт модель.
# Обратите внимание на объём: 5 функций — уже полсотни строк JSON-схем,
# которые пришлось бы держать синхронизированными с реальными сигнатурами
# функций вручную.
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
                "properties": {
                    "order_id": {"type": "string", "description": "Идентификатор заказа"},
                },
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
    """
    В разных версиях/библиотеках аргументы вызова функции могут прийти
    либо уже словарём, либо JSON-строкой, которую нужно распарсить
    вручную — ещё один пример ручной работы, которую фреймворк обычно
    берёт на себя незаметно.
    """
    if isinstance(raw_arguments, str):
        return json.loads(raw_arguments)
    return dict(raw_arguments)


def run_assistant(user_request: str) -> str:
    messages = [{"role": "user", "content": user_request}]

    response = ollama.chat(model=MODEL_NAME, messages=messages, tools=TOOLS)
    message = response["message"]
    messages.append(message)

    tool_calls = message.get("tool_calls")
    if not tool_calls:
        # Модель решила, что инструменты не нужны, и сразу ответила текстом.
        return message["content"]

    # Модель может запросить вызов НЕСКОЛЬКИХ инструментов за один ответ
    # (в нашем примере — get_orders и get_order_items одновременно).
    # Обязательно перебираем ВСЕ вызовы, а не только первый.
    for tool_call in tool_calls:
        function_name = tool_call["function"]["name"]
        function_args = parse_tool_arguments(tool_call["function"]["arguments"])

        function_result = NAMES_TO_FUNCTIONS[function_name](**function_args)

        messages.append(
            {
                "role": "tool",
                "content": str(function_result),
                "name": function_name,
            }
        )

    # Второй вызов модели — теперь с результатами всех инструментов в
    # истории — чтобы получить финальный ответ для пользователя.
    final_response = ollama.chat(model=MODEL_NAME, messages=messages)
    return final_response["message"]["content"]


if __name__ == "__main__":
    request = input("Запрос [Enter — пример по умолчанию]: ").strip() or DEFAULT_REQUEST
    print(f"\nЗапрос: {request}\n")

    answer = run_assistant(request)
    print("Ответ ассистента:", answer)

    print("\nТекущее состояние заказов:", dict(ORDERS))