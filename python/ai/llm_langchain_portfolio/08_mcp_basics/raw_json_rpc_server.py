"""
raw_json_rpc_server.py
-------------------------
Вариант БЕЗ фреймворка: реализуем сервер, который предоставляет
инструменты управления заказами (тот же домен, что и в проектах 05-06)
через голый HTTP + JSON-RPC — то есть вручную собираем тот же протокол,
на котором базируется MCP, но без библиотеки mcp.

MCP (Model Context Protocol) — это стандарт, а не готовая "магия": под
капотом он использует JSON-RPC 2.0 (формат сообщений) поверх HTTP/SSE
(транспорт). Здесь мы вручную реализуем эти же две вещи: разбор
JSON-RPC запроса (jsonrpc, id, method, params) и HTTP-сервер для его
приёма — то, что библиотека mcp скрывает за декораторами @mcp.tool().

Что здесь приходится делать руками:
1. Самим парсить тело HTTP-запроса и валидировать JSON-RPC структуру
2. Самим реализовывать метод "tools/list" (обнаружение возможностей —
   Capability Discovery из материала) — вручную собирать схему каждого
   инструмента
3. Самим реализовывать метод "tools/call" (вызов возможности — Capability
   Invocation) — вручную находить нужную функцию по имени и вызывать её
4. Самим формировать корректный формат JSON-RPC ответа (или ошибки)

Запуск:
    python 08_mcp_basics/raw_json_rpc_server.py
    (сервер поднимется на http://localhost:8765, оставьте терминал открытым)

Затем в другом терминале:
    python 08_mcp_basics/raw_json_rpc_client.py
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "localhost"
PORT = 8765

ORDERS = {
    "a42": ["prod_001", "prod_002"],
    "b61": [],
}
ORDER_IDS = ["a42", "b61"]


def create_order() -> str:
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


NAMES_TO_FUNCTIONS = {
    "create_order": create_order,
    "add_item_to_order": add_item_to_order,
    "remove_item_from_order": remove_item_from_order,
    "get_order_items": get_order_items,
    "get_orders": get_orders,
}

# "Обнаружение возможностей" в MCP — это ровно то же самое, что схемы
# инструментов в проекте 05, просто теперь эти схемы отдаются НЕ модели
# напрямую, а по сети через JSON-RPC любому клиенту, который спросит.
TOOLS_SCHEMA = [
    {
        "name": "create_order",
        "description": "Создать новый пустой заказ и получить его идентификатор",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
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
    {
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
    {
        "name": "get_order_items",
        "description": "Получить список товаров в заказе",
        "parameters": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "Идентификатор заказа"}},
            "required": ["order_id"],
        },
    },
    {
        "name": "get_orders",
        "description": "Получить список всех идентификаторов заказов",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
]


class JSONRPCHandler(BaseHTTPRequestHandler):
    """
    Реализует ровно ту структуру запрос-ответ, что описана в материале
    курса для JSON-RPC: Request (id, method, params) -> Response
    (тот же id, result или error).
    """

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length)

        try:
            request = json.loads(raw_body)
        except json.JSONDecodeError:
            self._send_error(None, -32700, "Parse error: невалидный JSON")
            return

        request_id = request.get("id")
        method = request.get("method")
        params = request.get("params", {})

        if method == "tools/list":
            self._send_result(request_id, {"tools": TOOLS_SCHEMA})

        elif method == "tools/call":
            tool_name = params.get("name")
            arguments = params.get("arguments", {})
            function = NAMES_TO_FUNCTIONS.get(tool_name)

            if function is None:
                self._send_error(request_id, -32601, f"Неизвестный инструмент: {tool_name}")
                return

            try:
                tool_output = function(**arguments)
            except TypeError as error:
                self._send_error(request_id, -32602, f"Неверные аргументы: {error}")
                return

            # Оборачиваем результат в формат "content", как это делает
            # настоящий MCP-протокол для ответа инструмента.
            self._send_result(request_id, {"content": [{"type": "text", "text": str(tool_output)}]})

        else:
            self._send_error(request_id, -32601, f"Неизвестный метод: {method}")

    def _send_result(self, request_id, result: dict) -> None:
        self._send_json({"jsonrpc": "2.0", "id": request_id, "result": result})

    def _send_error(self, request_id, code: int, message: str) -> None:
        self._send_json({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})

    def _send_json(self, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        # Подавляем стандартный лог http.server, чтобы вывод был чище —
        # для отладки можно убрать эту перегрузку.
        pass


if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), JSONRPCHandler)
    print(f"JSON-RPC сервер запущен на http://{HOST}:{PORT}")
    print("Оставьте это окно открытым и запустите raw_json_rpc_client.py в другом терминале.")
    print("Остановить: Ctrl+C\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")