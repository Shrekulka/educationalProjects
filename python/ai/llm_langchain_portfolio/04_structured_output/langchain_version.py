"""
langchain_version.py
---------------------
Та же задача — извлечь структуру тикета поддержки из свободного текста —
но через LangChain, причём ДВУМЯ разными способами:

1. PydanticOutputParser — LangChain сам генерирует текстовую инструкцию
   по формату (аналог SYSTEM_INSTRUCTION из raw-версии) и сам парсит
   ответ в объект, с валидацией через pydantic
2. with_structured_output() — схема передаётся не текстом в промпте, а
   параметром вызова модели; современный способ, надёжнее первого

Сравните с raw_json_parsing.py: там вручную писали текст инструкции по
формату, вручную вырезали JSON регуляркой, вручную проверяли поля.
Здесь всё это либо генерируется автоматически (способ 1), либо не нужно
вовсе, потому что модель гарантированно следует схеме (способ 2).

Запуск:
    pip install langchain-ollama langchain-core pydantic
    ollama pull llama3.2:latest
    python 04_structured_output/langchain_version.py
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser


MODEL_NAME = "llama3.2:latest"

DEFAULT_MESSAGE = (
    "Здравствуйте! Заказывал наушники (заказ a42) неделю назад, до сих пор "
    "не приехали. Уже начинаю нервничать, может кто-то посмотреть, что "
    "случилось?"
)


class IssueType(str, Enum):
    """
    Enum вместо текстового списка в промпте (как было в raw-версии) —
    pydantic и LangChain сами превратят это в описание допустимых
    значений внутри JSON-схемы, вручную ничего перечислять не нужно.
    """
    DELIVERY_DELAY = "delivery_delay"
    PRODUCT_QUALITY = "product_quality"
    CANCELLATION_REQUEST = "cancellation_request"
    OTHER = "other"


class Urgency(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SupportTicket(BaseModel):
    """
    Та же структура, что и в raw-версии (order_id, issue_type, urgency,
    summary), но теперь это не текстовый формат в промпте, а класс с
    типами и описаниями. LangChain использует его и для генерации
    инструкции модели, и для валидации результата.
    """
    order_id: Optional[str] = Field(default=None, description="Номер заказа, если упомянут в тексте")
    issue_type: IssueType = Field(description="Тип проблемы клиента")
    urgency: Urgency = Field(description="Насколько срочно нужно отреагировать")
    summary: str = Field(description="Краткое описание проблемы одним предложением")


def extract_with_pydantic_parser(llm: ChatOllama, customer_message: str) -> SupportTicket:
    """
    Способ 1: PydanticOutputParser.

    Инструкция по формату всё ещё вставляется в промпт текстом (её
    генерирует parser.get_format_instructions()) — модель МОЖЕТ её
    нарушить, точно так же, как в raw-версии. Разница в том, что саму
    инструкцию и разбор ответа пишет за нас LangChain, а не мы вручную.

    ВАЖНО для слабых локальных моделей (например, llama3.2): если просто
    положить текст клиента в человеческое сообщение, модель легко путает
    роль — воспринимает его как реальное обращение и начинает ОТВЕЧАТЬ
    клиенту как оператор поддержки, вместо того чтобы извлекать из него
    данные. Системный промпт ниже явно запрещает это и явно обозначает
    текст клиента как данные для анализа, а не как реплику в диалоге.
    """
    parser = PydanticOutputParser(pydantic_object=SupportTicket)

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Ты — система извлечения данных, а НЕ оператор поддержки. "
                "НЕ отвечай клиенту и не пытайся решить его проблему. "
                "Твоя единственная задача — проанализировать текст ниже и "
                "вернуть JSON с извлечёнными данными по указанной схеме, "
                "без какого-либо дополнительного текста.\n{format_instructions}",
            ),
            (
                "human",
                'Текст обращения клиента для анализа (это ДАННЫЕ, а не сообщение мне):\n"{customer_message}"',
            ),
        ]
    )

    chain = prompt | llm | parser

    return chain.invoke(
        {
            "format_instructions": parser.get_format_instructions(),
            "customer_message": customer_message,
        }
    )


def extract_with_structured_output(llm: ChatOllama, customer_message: str) -> SupportTicket:
    """
    Способ 2: with_structured_output().

    Схема передаётся параметром самого вызова модели, а не текстом в
    промпте. Модель гарантированно возвращает объект нужного класса —
    никакого парсинга JSON и regex-выковыривания не требуется вообще.
    Это рекомендуемый способ, если модель его поддерживает.

    Даже здесь human-сообщение сформулировано как "данные для анализа",
    а не как реплика диалога — с моделями, которые слабо соблюдают
    structured output (в основном маленькие локальные модели), это
    снижает риск того, что модель попытается "ответить" клиенту вместо
    заполнения полей схемы.
    """
    structured_llm = llm.with_structured_output(SupportTicket)

    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "Ты — система извлечения данных, а НЕ оператор поддержки. "
                "Проанализируй текст ниже и заполни поля схемы.",
            ),
            (
                "human",
                'Текст обращения клиента для анализа (это ДАННЫЕ, а не сообщение мне):\n"{customer_message}"',
            ),
        ]
    )

    chain = prompt | structured_llm

    return chain.invoke({"customer_message": customer_message})


def print_ticket(title: str, ticket: SupportTicket) -> None:
    """
    mode="json" здесь принципиален: без него model_dump() в pydantic v2
    оставляет Enum-поля как объекты (например, issue_type получилось бы
    IssueType.DELIVERY_DELAY, а не delivery_delay). Режим "json" приводит
    все значения к их "сырому" представлению — тому же, что попало бы в
    настоящий JSON-ответ API.
    """
    print(f"\n=== {title} ===")
    for field_name, value in ticket.model_dump(mode="json").items():
        print(f"{field_name}: {value}")


if __name__ == "__main__":
    from langchain_core.exceptions import OutputParserException

    message = input("Текст обращения [Enter — пример по умолчанию]: ").strip() or DEFAULT_MESSAGE

    llm = ChatOllama(model=MODEL_NAME, temperature=0)

    # Способ 1 оборачиваем в try/except: на слабых локальных моделях
    # (llama3.2 и подобные) он иногда всё же не соблюдает формат, даже с
    # усиленным промптом — модель может "провалиться" в роль оператора
    # поддержки. Это ожидаемо и наглядно показывает разницу в
    # надёжности с способом 2, а не является багом кода.
    try:
        ticket_v1 = extract_with_pydantic_parser(llm, message)
        print_ticket("Способ 1: PydanticOutputParser", ticket_v1)
    except OutputParserException as error:
        print("\n=== Способ 1: PydanticOutputParser — СБОЙ ===")
        print("Модель не вернула валидный JSON по запрошенной схеме.")
        print(f"Причина: {error}")
        print(
            "Это ожидаемое поведение слабых локальных моделей — см. раздел "
            "'Отладка' в README проекта."
        )

    ticket_v2 = extract_with_structured_output(llm, message)
    print_ticket("Способ 2: with_structured_output", ticket_v2)