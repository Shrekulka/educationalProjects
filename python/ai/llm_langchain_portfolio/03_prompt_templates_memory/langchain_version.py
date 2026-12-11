# llm_langchain_portfolio/03_prompt_templates_memory/langchain_version.py

"""
langchain_version.py
---------------------
Тот же многоходовой чат с экспертом, но через LangChain:
- ChatPromptTemplate + MessagesPlaceholder вместо ручной сборки списка
- trim_messages вместо наивного среза history[-N:]
- LangGraph (StateGraph + MemorySaver) вместо ручного history.append()
  после каждого ответа модели

Сравните с raw_manual_history.py: там мы САМИ отвечали за порядок
сообщений, обрезку и дозапись ответа в историю. Здесь порядок и дозапись
берёт на себя граф с чекпоинтером — вы просто вызываете graph.invoke(...).

Почему LangGraph, а не RunnableWithMessageHistory (более короткая
LCEL-обёртка для того же самого, которую вы, возможно, встретите в
других материалах, включая курс, на основе которого построен этот
проект). Причин три:
1. Сам LangChain отмечает, что для новых проектов состояние диалога
   стоит держать в чекпоинтере LangGraph (MemorySaver и аналоги), а не
   в отдельных объектах истории — это даёт явный контроль над тем, что
   и когда сохраняется, и не плодит вторую систему хранения состояния
   рядом с той, что уже используется для графов (проект 06).
2. У RunnableWithMessageHistory заведена CVE-2026-44843: в путях
   десериализации, использующих широкий allowlist load(), внешние
   данные могут быть превращены в «живые» объекты AIMessage/
   HumanMessage/SystemMessage и осесть в истории диалога — то есть
   отравить память чат-бота чужими сообщениями. LangGraph-чекпоинтер
   этому конкретному классу атак не подвержен, так как не выполняет
   такую десериализацию произвольных данных в объекты сообщений.
3. Проект 06 этой же серии уже вводит StateGraph — если и здесь память
   строить на графе, оба проекта учат одному и тому же механизму
   состояния, а не двум параллельным.

Запуск:
    pip install langchain-ollama langchain-core langgraph
    ollama pull llama3.2:latest
    python 03_prompt_templates_memory/langchain_version.py
"""

from typing import Annotated

from typing_extensions import TypedDict

from langchain_ollama import ChatOllama
from langchain_core.messages import AIMessage, HumanMessage, trim_messages
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages


MODEL_NAME = "llama3.2:latest"
DEFAULT_DOMAIN = "программирование"
EXAMPLE_DOMAINS = ["программирование", "история", "кулинария", "космос", "финансы", "психология"]
EXIT_COMMANDS = {"/exit", "/bye", "выход"}

DEFAULT_THREAD_ID = "console-user"


class ChatState(TypedDict):
    """
    Состояние графа: единственное поле messages хранит весь диалог.

    Annotated[..., add_messages] — это редьюсер: при каждом обновлении
    состояния новые сообщения ДОБАВЛЯЮТСЯ к списку, а не заменяют его
    целиком (как было бы без редьюсера). Именно этот механизм и
    заменяет собой ручной history.append() из raw-версии.
    """

    messages: Annotated[list, add_messages]


def ask_with_default(prompt: str, default: str) -> str:
    raw = input(f"{prompt} [{default}]: ").strip()
    return raw if raw else default


def build_graph(domain: str):
    """
    Собирает граф из одного узла: промпт -> триммер -> модель.

    Узел call_model вызывается заново на каждую реплику пользователя.
    На вход он получает ПОЛНОЕ состояние (весь накопленный диалог из
    чекпоинтера), сам собирает промпт и обрезает историю — а возвращает
    только новое сообщение; куда его добавить, решает редьюсер
    add_messages в ChatState, а не код узла.

    :param domain: тема экспертизы, зашивается в системный промпт узла.
    :return: скомпилированный граф с чекпоинтером в памяти процесса.
    """
    llm = ChatOllama(model=MODEL_NAME, temperature=0)

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", f"Ты эксперт в области {domain}. Отвечай кратко, 2-3 предложения."),
            MessagesPlaceholder("history"),
        ]
    )

    # В отличие от наивного history[-N:] в raw-версии, здесь обрезка
    # гарантированно не разрывает пару "вопрос-ответ" (start_on/end_on)
    # и всегда сохраняет системное сообщение (include_system=True).
    trimmer = trim_messages(
        strategy="last",      # отвечает за способ извлечения сообщений, может быть last, тогда извлекаются последние сообщения, может быть first, тогда извлекаются первые сообщения
        token_counter=len,    # для простоты: 1 сообщение = 1 "токен"
        max_tokens=10,        # максимальное допустимое количество токенов, на основании которого будут извлекаться сообщения. Т.к. token_counter является len, то каждое сообщение равносильно одному токену и max_tokens равноценно числу сообщений. Если бы использовалась какая-то модель, то сообщения бы отбирались таким образом, чтобы не выйти за лимит max_tokens
        start_on="human",     # с какой роли должен начинаться выходной список сообщений
        end_on="human",       # какой ролью заканчивается выходной список сообщений
        include_system=True,  # позволяет указать, что нужно включить системное сообщение в выходной список сообщений
        allow_partial=False,  # позволяет указать, что разрешается обрезать сообщения, если они не влезают по токену и в качестве token_counter установлена LLM
    )

    prepare_messages = prompt | trimmer  # .invoke({"history": ...}) -> готовый list[BaseMessage]

    def call_model(state: ChatState) -> dict:
        """
        Узел графа: строит обрезанный промпт из текущего состояния,
        стримит ответ модели в консоль и возвращает его как новое
        сообщение для добавления в state["messages"].

        Печать чанков — прямо здесь, а не снаружи в chat_loop(): узел
        получает то же самое streaming-соединение с Ollama, которое
        раньше держала цепочка `prompt | trimmer | llm | StrOutputParser()`
        в chat_loop(), и это самый прямой способ сохранить потоковый
        вывод, не опираясь на более тонкие режимы стриминга самого графа.

        :param state: текущее состояние — весь накопленный диалог.
        :return: словарь с одним новым сообщением; add_messages сам
            допишет его к state["messages"], а не заменит список.
        """
        messages = prepare_messages.invoke({"history": state["messages"]})

        chunks = []
        for chunk in llm.stream(messages):
            print(chunk.content, end="", flush=True)
            chunks.append(chunk.content)
        print()

        return {"messages": [AIMessage(content="".join(chunks))]}

    graph_builder = StateGraph(ChatState)
    graph_builder.add_node("model", call_model)
    graph_builder.add_edge(START, "model")
    graph_builder.add_edge("model", END)

    # MemorySaver хранит состояние только в оперативной памяти процесса
    # — при перезапуске скрипта диалог пропадает. Для учебного примера
    # это осознанный выбор: не требует поднятия базы данных, чтобы
    # просто запустить и посмотреть, как работает механизм.
    #
    # В реальном приложении, где историю нужно сохранять между
    # перезапусками сервера, меняется ТОЛЬКО чекпоинтер — сам граф
    # (узлы, рёбра, call_model) не трогается:
    #
    #   from langgraph.checkpoint.postgres import PostgresSaver
    #   with PostgresSaver.from_conn_string("postgresql://user:pass@localhost:5432/chatdb") as checkpointer:
    #       checkpointer.setup()
    #       graph = graph_builder.compile(checkpointer=checkpointer)
    #
    # Для сценариев, где важна скорость чтения/записи, а не долговременное
    # хранение в реляционной БД, есть аналогичный чекпоинтер на Redis
    # (пакет langgraph-checkpoint-redis, класс RedisSaver) — меняется та
    # же одна строка.
    checkpointer = MemorySaver()
    return graph_builder.compile(checkpointer=checkpointer)


def chat_loop() -> None:
    print("=== Консольный чат с экспертом (LangChain) ===")
    print(f"Примеры тем: {', '.join(EXAMPLE_DOMAINS)}")
    domain = ask_with_default("Тема экспертизы", DEFAULT_DOMAIN)
    print(f"\nЭксперт по теме «{domain}» на связи. Для выхода: /exit\n")

    graph = build_graph(domain)

    # thread_id — это то же самое, чем в RunnableWithMessageHistory был
    # бы session_id: идентификатор диалога, по которому чекпоинтер
    # достаёт нужную историю. В приложении с несколькими пользователями
    # у каждого был бы свой thread_id.
    config = {"configurable": {"thread_id": DEFAULT_THREAD_ID}}

    while True:
        user_input = input("Вы: ").strip()
        if user_input.lower() in EXIT_COMMANDS:
            print("Пока!")
            break
        if not user_input:
            continue

        print("Bot: ", end="")
        # Мы НЕ дописываем историю вручную нигде в этом цикле: на вход
        # графу идёт только новое сообщение пользователя, а весь
        # накопленный диалог граф сам подтягивает из чекпоинтера по
        # thread_id и сам же дописывает туда новый ответ модели —
        # именно это и берёт на себя редьюсер add_messages в ChatState.
        graph.invoke({"messages": [HumanMessage(user_input)]}, config=config)


if __name__ == "__main__":
    try:
        chat_loop()
    except KeyboardInterrupt:
        print("\n\nПрограмма остановлена пользователем.")
