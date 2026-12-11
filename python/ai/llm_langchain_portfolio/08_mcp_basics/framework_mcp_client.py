"""
framework_mcp_client.py
--------------------------
Клиент к framework_mcp_server.py через официальную библиотеку mcp.
Сравните с raw_json_rpc_client.py: там вручную формировался словарь
JSON-RPC и парсился ответ, здесь просто вызываются методы
session.list_tools() / session.call_tool() — вся механика JSON-RPC
поверх транспорта скрыта библиотекой.

Ключевое отличие от raw-версии видно и в архитектуре: клиент здесь сам
ЗАПУСКАЕТ сервер как подпроцесс через stdio (стандартный ввод/вывод) —
это стандартный способ работы MCP в приложениях типа Claude Desktop или
Cursor: хост запускает MCP-сервер локально и общается с ним через stdio,
а не через отдельный HTTP-порт, как в нашей raw-версии.

Запуск (НЕ требует отдельного запуска сервера в другом терминале —
клиент сам его запускает как подпроцесс; можно запускать из любой
директории):
    pip install "mcp[cli]"
    python 08_mcp_basics/framework_mcp_client.py
"""

import asyncio
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


# Абсолютный путь к серверу, от расположения ЭТОГО файла, а не от
# текущей рабочей директории процесса. StdioServerParameters запускает
# сервер как подпроцесс, который наследует cwd того, кто его запустил —
# относительная строка "framework_mcp_server.py" сработала бы только
# при запуске из этой же папки, а с абсолютным путём это неважно.
SERVER_SCRIPT = str(Path(__file__).resolve().parent / "framework_mcp_server.py")

SERVER_PARAMS = StdioServerParameters(
    command="python3",
    args=[SERVER_SCRIPT],
)


async def main() -> None:
    async with stdio_client(SERVER_PARAMS) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            def extract_text(call_result) -> str:
                """
                Важная особенность MCP: если инструмент возвращает список
                (например, get_orders() -> ["a42", "b61"]), библиотека
                автоматически разбивает его на НЕСКОЛЬКО отдельных
                TextContent-элементов — по одному на элемент списка, а не
                один текст со всем списком целиком. Если бы мы брали только
                call_result.content[0].text, увидели бы лишь первый элемент
                и потеряли остальные. Поэтому текст нужно собирать со ВСЕХ
                элементов content.
                """
                return ", ".join(item.text for item in call_result.content)

            print("1) Обнаружение возможностей (Capability Discovery): list_tools()")
            tools_response = await session.list_tools()
            for tool in tools_response.tools:
                print(f"   - {tool.name}: {tool.description}")

            print("\n2) Вызов возможности (Capability Invocation): create_order")
            create_result = await session.call_tool("create_order", {})
            new_order_id = extract_text(create_result)
            print(f"   Результат: {new_order_id}")

            print(f"\n3) Добавляем товар в заказ {new_order_id}")
            add_result = await session.call_tool(
                "add_item_to_order", {"order_id": new_order_id, "item_id": "prod_500"}
            )
            print(f"   Результат: {extract_text(add_result)}")

            print(f"\n4) Проверяем содержимое заказа {new_order_id}")
            items_result = await session.call_tool("get_order_items", {"order_id": new_order_id})
            print(f"   Результат: {extract_text(items_result)}")

            print("\n5) Список всех заказов")
            orders_result = await session.call_tool("get_orders", {})
            print(f"   Результат: {extract_text(orders_result)}")

            # Дополнительно: чтение ресурса (в raw-версии такого примитива
            # не было вообще — Resource специфичен для MCP)
            print("\n6) Чтение ресурса: orders://policy/returns")
            resource_result = await session.read_resource("orders://policy/returns")
            print(f"   Результат: {resource_result.contents[0].text}")

            # И чтение готового промпта
            print("\n7) Получение готового промпта: support_assistant_prompt")
            prompt_result = await session.get_prompt("support_assistant_prompt")
            print(f"   Результат: {prompt_result.messages[0].content.text}")


if __name__ == "__main__":
    asyncio.run(main())