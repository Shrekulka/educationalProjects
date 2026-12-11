# llm_langchain_portfolio/01_raw_vs_langchain_basics/langchain_version.py

"""
langchain_version.py
---------------------
Тот же самый функционал, что и в raw_ollama.py, но через LangChain.

Что изменилось:
1. Сообщения — это объекты (SystemMessage, HumanMessage), а не словари
2. Ответ — сразу готовый объект AIMessage с атрибутом .content,
   не нужно лезть в структуру словаря вручную
3. Если захотим сменить модель на OpenAI/Mistral — меняем ТОЛЬКО
   одну строку создания llm, остальной код не трогаем
   (см. функцию ask_expert_with_openai в конце файла — закомментирована,
   но видно, что меняется только конструктор модели)

Запуск:
    pip install langchain-ollama langchain-core
    ollama pull llama3.2:latest        # один раз, если модели ещё нет
    python 01_raw_vs_langchain_basics/langchain_version.py
"""

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_ollama import ChatOllama

MODEL_NAME = "llama3.2:latest"

DEFAULT_DOMAIN = "программирование"
DEFAULT_QUESTION = "Почему Python называют интерпретируемым языком?"
EXAMPLE_DOMAINS = ["программирование", "история", "кулинария", "космос", "финансы", "психология"]


def ask_with_default(prompt: str, default: str) -> str:
    """
    Спрашивает строку в консоли и показывает значение по умолчанию прямо
    в подсказке, в квадратных скобках — как в привычных CLI (git, npm init).
    Пустой ответ (просто Enter) — используется default.
    """
    raw = input(f"{prompt} [{default}]: ").strip()
    return raw if raw else default


def get_domain_and_question() -> tuple[str, str]:
    """
    Собирает тему и вопрос у пользователя вместо жёстко заданных значений.
    Показывает примеры тем, чтобы не заставлять гадать формат ввода.
    """
    print("=== Свой вопрос эксперту ===")
    print(f"Примеры тем: {', '.join(EXAMPLE_DOMAINS)}")
    print("(просто Enter — берётся значение по умолчанию в квадратных скобках)\n")

    domain = ask_with_default("Тема экспертизы", DEFAULT_DOMAIN)

    # Дефолтный вопрос про Python уместен только для дефолтной темы —
    # если тему сменили, подставляем нейтральный вопрос под новую тему.
    question_default = (
        DEFAULT_QUESTION
        if domain == DEFAULT_DOMAIN
        else f"Расскажи что-нибудь интересное про тему «{domain}»"
    )
    question = ask_with_default(f"Вопрос по теме «{domain}»", question_default)

    return domain, question


def ask_expert(llm: ChatOllama, domain: str, question: str) -> str:
    """
    Задаёт вопрос модели-эксперту. Сравните с raw_ollama.py:
    - messages — список объектов, а не словарей
    - результат invoke() — готовый AIMessage, текст сразу в .content
    """
    messages = [
        SystemMessage(content=f"Ты эксперт в области {domain}. Отвечай кратко, 2-3 предложения."),
        HumanMessage(content=question),
    ]

    ai_message = llm.invoke(messages)
    return ai_message.content


def ask_expert_streaming(llm: ChatOllama, domain: str, question: str) -> None:
    """
    Потоковый режим — сравните с raw_ollama.py:
    там был ручной цикл с проверкой chunk['message']['content'],
    здесь просто chunk.content — LangChain уже привёл ответ к единому виду.
    """
    messages = [
        SystemMessage(content=f"Ты эксперт в области {domain}. Отвечай кратко."),
        HumanMessage(content=question),
    ]

    print("Bot: ", end="")
    for chunk in llm.stream(messages):
        print(chunk.content, end="", flush=True)
    print()


if __name__ == "__main__":
    try:
        domain, question = get_domain_and_question()

        llm = ChatOllama(model=MODEL_NAME, temperature=0)

        print(f"\nВопрос эксперту по теме «{domain}»: {question}\n")

        print("=== Обычный вызов (invoke) ===")
        answer = ask_expert(llm, domain, question)
        print("Bot:", answer)

        print("\n=== Потоковый вызов (stream) ===")
        ask_expert_streaming(llm, domain, question)

    except KeyboardInterrupt:
        print("\n\nПрограмма остановлена пользователем.")

    # ------------------------------------------------------------------
    # Демонстрация главной "фишки" LangChain: смена вендора без переписывания
    # логики. Раскомментируйте, если есть ключ OpenAI:
    #
    # from langchain_openai import ChatOpenAI
    # llm_openai = ChatOpenAI(model="gpt-4o-mini", api_key="...")
    # answer = ask_expert(llm_openai, domain, question)  # та же функция!
    # print(answer)
    # ------------------------------------------------------------------
