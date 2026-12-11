"""
raw_json_rpc_client.py
-------------------------
Клиент к raw_json_rpc_server.py — вручную формирует JSON-RPC запросы и
разбирает ответы. Демонстрирует ровно тот процесс коммуникации, что
описан в материале курса: Client Connection -> Capability Discovery
(tools/list) -> Capability Invocation (tools/call) -> Result Integration.

Что здесь приходится делать руками:
1. Самим формировать структуру JSON-RPC запроса (jsonrpc, id, method, params)
2. Самим отправлять HTTP POST и разбирать JSON-ответ
3. Самим проверять, пришла ли ошибка, и обрабатывать её
4. Самим вытаскивать текст результата из вложенной структуры "content"

Запуск (сначала должен быть запущен raw_json_rpc_server.py в другом терминале):
    python 08_mcp_basics/raw_json_rpc_client.py
"""

import uuid

import requests


SERVER_URL = "http://localhost:8765"


def call_rpc(method: str, params: dict | None = None) -> dict:
    request = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": method,
        "params": params or {},
    }
    response = requests.post(SERVER_URL, json=request, timeout=(5, 30))
    data = response.json()

    if "error" in data:
        raise RuntimeError(f"[{data['error']['code']}] {data['error']['message']}")

    return data["result"]


def call_tool(name: str, arguments: dict | None = None) -> str:
    """Вызывает инструмент и вытаскивает текст из формата content вручную."""
    result = call_rpc("tools/call", {"name": name, "arguments": arguments or {}})
    return result["content"][0]["text"]


if __name__ == "__main__":
    print("1) Обнаружение возможностей (Capability Discovery): tools/list")
    tools = call_rpc("tools/list")["tools"]
    for tool in tools:
        print(f"   - {tool['name']}: {tool['description']}")

    print("\n2) Вызов возможности (Capability Invocation): create_order")
    new_order_id = call_tool("create_order")
    print(f"   Результат: {new_order_id}")

    print(f"\n3) Добавляем товар в заказ {new_order_id}")
    add_result = call_tool("add_item_to_order", {"order_id": new_order_id, "item_id": "prod_500"})
    print(f"   Результат: {add_result}")

    print(f"\n4) Проверяем содержимое заказа {new_order_id}")
    items = call_tool("get_order_items", {"order_id": new_order_id})
    print(f"   Результат: {items}")

    print("\n5) Список всех заказов")
    all_orders = call_tool("get_orders")
    print(f"   Результат: {all_orders}")