"""
raw_json_parsing.py
---------------------
Вариант БЕЗ фреймворка: извлекаем структурированные данные из свободного
текста обращения клиента в поддержку, полагаясь на то, что модель
"вежливо согласится" вернуть JSON — и разбирая результат вручную.

Что здесь приходится делать руками:
1. Самим писать текстовую инструкцию по формату ответа внутри промпта
   (никакой гарантии, что модель её не нарушит)
2. Самим парсить ответ через json.loads() и ловить JSONDecodeError,
   если модель обернула JSON в лишний текст или добавила markdown-разметку
   (```json ... ```)
3. Самим проверять, что все обязательные поля на месте — модель может
   их просто пропустить, и без проверки вы получите KeyError где-то
   дальше в коде, а не понятную ошибку сразу

Задача: превратить свободный текст обращения клиента в структуру с
полями order_id, issue_type, urgency, summary — то, что дальше можно
было бы передать в реальную систему тикетов.

Запуск:
    pip install ollama
    ollama pull llama3.2:latest
    python 04_structured_output/raw_json_parsing.py
"""

import json
import re

import ollama


MODEL_NAME = "llama3.2:latest"

VALID_ISSUE_TYPES = ["delivery_delay", "product_quality", "cancellation_request", "other"]
VALID_URGENCY_LEVELS = ["low", "medium", "high"]

DEFAULT_MESSAGE = (
    "Здравствуйте! Заказывал наушники (заказ a42) неделю назад, до сих пор "
    "не приехали. Уже начинаю нервничать, может кто-то посмотреть, что "
    "случилось?"
)

# Инструкция по формату — целиком текстовая, вставляется прямо в промпт.
# Модель может как угодно её нарушить: добавить лишний текст, обернуть
# JSON в блок ```json, пропустить поле, использовать другое значение для
# issue_type, не входящее в список.
SYSTEM_INSTRUCTION = f"""Ты помощник службы поддержки. Извлеки из сообщения клиента структурированные данные и верни ТОЛЬКО JSON без каких-либо пояснений, в следующем формате:

{{
    "order_id": "<номер заказа строкой, или null если не упомянут>",
    "issue_type": "<одно из: {', '.join(VALID_ISSUE_TYPES)}>",
    "urgency": "<одно из: {', '.join(VALID_URGENCY_LEVELS)}>",
    "summary": "<краткое описание проблемы одним предложением>"
}}"""


def extract_json_from_text(raw_text: str) -> str:
    """
    Модель нередко оборачивает JSON в markdown-разметку (```json ... ```)
    или добавляет пояснения до/после. Приходится вручную вытаскивать
    именно JSON-объект из произвольного текста через regex.
    """
    match = re.search(r"\{.*\}", raw_text, re.DOTALL)
    return match.group(0) if match else raw_text


def validate_ticket_data(data: dict) -> dict:
    """
    Ручная проверка структуры: все обязательные поля на месте, значения
    issue_type/urgency входят в допустимый список. Если что-то не так —
    подставляем безопасные значения по умолчанию, а не падаем с KeyError
    где-то в другом месте программы.
    """
    validated = {
        "order_id": data.get("order_id"),
        "issue_type": data.get("issue_type") if data.get("issue_type") in VALID_ISSUE_TYPES else "other",
        "urgency": data.get("urgency") if data.get("urgency") in VALID_URGENCY_LEVELS else "medium",
        "summary": data.get("summary", "(не удалось извлечь краткое описание)"),
    }
    return validated


def extract_ticket_data(customer_message: str) -> dict:
    response = ollama.chat(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": SYSTEM_INSTRUCTION},
            {"role": "user", "content": customer_message},
        ],
    )
    raw_content = response["message"]["content"]

    json_text = extract_json_from_text(raw_content)

    try:
        parsed = json.loads(json_text)
    except json.JSONDecodeError as error:
        # Модель могла вернуть невалидный JSON — например, забыть закрыть
        # скобку. Без этого except программа просто упала бы здесь.
        print(f"⚠️  Не удалось распарсить JSON от модели: {error}")
        print(f"    Сырой ответ модели: {raw_content!r}")
        return validate_ticket_data({})

    return validate_ticket_data(parsed)


if __name__ == "__main__":
    message = input("Текст обращения [Enter — пример по умолчанию]: ").strip() or DEFAULT_MESSAGE

    ticket = extract_ticket_data(message)

    print("\n=== Извлечённый тикет ===")
    for key, value in ticket.items():
        print(f"{key}: {value}")