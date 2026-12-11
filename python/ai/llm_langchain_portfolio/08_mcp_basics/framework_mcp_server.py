"""
framework_mcp_server.py
--------------------------
Тот же домен управления заказами, что и в raw_json_rpc_server.py, но
через официальную библиотеку mcp — вместо ручного разбора JSON-RPC и
ручного HTTP-сервера здесь всего лишь декораторы @mcp.tool().

Важное примечание про версию библиотеки: материал курса написан под
mcp 1.x, где нужный класс назывался FastMCP и импортировался как
`from mcp.server.fastmcp import FastMCP`. На момент написания этого
файла актуальна mcp 2.x, где класс переименован в MCPServer
(`from mcp.server.mcpserver import MCPServer`) — сама механика и
декораторы (@mcp.tool(), @mcp.resource(), @mcp.prompt()) не изменились,
изменилось только название класса и путь импорта. Это тот же тип
изменений, что мы уже видели с AgentExecutor -> LangGraph (проект 06) и
BM25Retriever, постепенно покидающим langchain_community (проект 07).

Помимо тулов (как в raw-версии) здесь также показаны два других
примитива MCP из материала курса — Resource (данные только для чтения)
и Prompt (готовый шаблон для LLM).

Запуск:
    pip install "mcp[cli]"
    python 08_mcp_basics/framework_mcp_server.py
    (сервер будет слушать stdin/stdout — предназначен для запуска клиентом,
    см. framework_mcp_client.py, а не для прямого запуска в терминале)
"""

from mcp.server.mcpserver import MCPServer


mcp = MCPServer("Orders MCP-Server")

ORDERS = {
    "a42": ["prod_001", "prod_002"],
    "b61": [],
}
ORDER_IDS = ["a42", "b61"]


@mcp.tool()
def create_order() -> str:
    """Создать новый пустой заказ и получить его идентификатор"""
    import uuid

    order_id = str(uuid.uuid4())[:8]
    ORDERS[order_id] = []
    ORDER_IDS.append(order_id)
    return order_id


@mcp.tool()
def add_item_to_order(order_id: str, item_id: str) -> str:
    """Добавить товар в существующий заказ"""
    if order_id not in ORDERS:
        return f"Заказ {order_id} не найден"
    ORDERS[order_id].append(item_id)
    return f"Товар {item_id} добавлен в заказ {order_id}"


@mcp.tool()
def remove_item_from_order(order_id: str, item_id: str) -> str:
    """Удалить товар из заказа"""
    if order_id not in ORDERS:
        return f"Заказ {order_id} не найден"
    if item_id not in ORDERS[order_id]:
        return f"Товара {item_id} нет в заказе {order_id}"
    ORDERS[order_id].remove(item_id)
    return f"Товар {item_id} удалён из заказа {order_id}"


@mcp.tool()
def get_order_items(order_id: str) -> list:
    """Получить список товаров в заказе"""
    return ORDERS.get(order_id, [])


@mcp.tool()
def get_orders() -> list:
    """Получить список всех идентификаторов заказов"""
    return ORDER_IDS


# Ресурс (Resource) — данные только для чтения, не требующие аргументов
# вызова функции, а адресуемые по URI (как в материале курса:
# orders://delivery/{company})
@mcp.resource("orders://policy/returns")
def returns_policy_resource() -> str:
    """Политика возврата товара — для обогащения контекста LLM без вызова инструмента"""
    return "Вернуть товар можно в течение 14 дней с момента получения."


# Промпт (Prompt) — готовый шаблон роли для LLM, который клиент может
# запросить и использовать как системное сообщение.
@mcp.prompt()
def support_assistant_prompt() -> str:
    """Готовый системный промпт для ассистента поддержки по заказам"""
    return "Ты вежливый ассистент службы поддержки интернет-магазина, отвечающий на вопросы о заказах."


if __name__ == "__main__":
    mcp.run()