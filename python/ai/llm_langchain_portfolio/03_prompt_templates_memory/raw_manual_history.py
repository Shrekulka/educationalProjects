# llm_langchain_portfolio/03_prompt_templates_memory/raw_manual_history.py

"""
raw_manual_history.py
----------------------
Вариант БЕЗ фреймворка: многоходовой чат с экспертом, история диалога
хранится вручную в обычном Python-списке словарей.

Что здесь приходится делать руками:
1. Заводить список history = [...] и самим следить за порядком сообщений
2. После каждого ответа модели самим дописывать его в history —
   один пропущенный append() и модель "забудет", что сама сказала
3. Самим решать, что делать, когда история становится слишком длинной —
   здесь применена самая грубая защита: обрезка по количеству последних
   сообщений (history[-MAX_HISTORY_MESSAGES:]), без учёта того, что
   некоторые модели считают токены, а не сообщения, и без гарантии, что
   после обрезки список начинается/заканчивается "правильной" ролью

Запуск:
    pip install ollama
    ollama pull llama3.2:latest
    python 03_prompt_templates_memory/raw_manual_history.py
"""

import ollama


MODEL_NAME = "llama3.2:latest"

# Простая защита от переполнения контекста: храним не больше N последних
# сообщений (не считая системного). Это НАИВНЫЙ способ — просто отрезаем
# хвост списка, не заботясь о том, с какой роли он начинается/заканчивается.
MAX_HISTORY_MESSAGES = 10

DEFAULT_DOMAIN = "программирование"
EXAMPLE_DOMAINS = ["программирование", "история", "кулинария", "космос", "финансы", "психология"]
EXIT_COMMANDS = {"/exit", "/bye", "выход"}


def ask_with_default(prompt: str, default: str) -> str:
    raw = input(f"{prompt} [{default}]: ").strip()
    return raw if raw else default


def trim_history_naively(history: list[dict], system_message: dict) -> list[dict]:
    """
    "Бедный" способ обрезки истории: берём системное сообщение + последние
    MAX_HISTORY_MESSAGES сообщений диалога. Никакой проверки на роль
    первого/последнего сообщения после обрезки — если отрежем ровно
    посередине пары "вопрос-ответ", модель может увидеть ответ без
    вопроса, к которому он относится.

    Сравните с langchain_version.py, где trim_messages умеет резать
    аккуратно, с гарантией целостности пар сообщений (start_on/end_on).
    """
    dialogue_only = history[1:]  # всё, кроме системного сообщения (оно всегда первое)
    trimmed_dialogue = dialogue_only[-MAX_HISTORY_MESSAGES:]
    return [system_message] + trimmed_dialogue


def chat_loop() -> None:
    print("=== Консольный чат с экспертом (без фреймворка) ===")
    print(f"Примеры тем: {', '.join(EXAMPLE_DOMAINS)}")
    domain = ask_with_default("Тема экспертизы", DEFAULT_DOMAIN)
    print(f"\nЭксперт по теме «{domain}» на связи. Для выхода: /exit\n")

    system_message = {
        "role": "system",
        "content": f"Ты эксперт в области {domain}. Отвечай кратко, 2-3 предложения.",
    }
    # История хранится вручную — вот он, тот самый список, за которым
    # приходится следить самостоятельно на каждом шаге цикла.
    history = [system_message]

    while True:
        user_input = input("Вы: ").strip()
        if user_input.lower() in EXIT_COMMANDS:
            print("Пока!")
            break
        if not user_input:
            continue

        history.append({"role": "user", "content": user_input})

        # Обрезаем историю ПЕРЕД вызовом модели, чтобы не отправить
        # слишком длинный контекст.
        history = trim_history_naively(history, system_message)

        stream = ollama.chat(model=MODEL_NAME, messages=history, stream=True)

        print("Bot: ", end="")
        full_answer = ""
        for chunk in stream:
            piece = chunk["message"]["content"]
            print(piece, end="", flush=True)
            full_answer += piece
        print()

        # Критически важный шаг, который легко забыть: без этой строки
        # модель не будет "помнить" собственный ответ на следующем ходе.
        history.append({"role": "assistant", "content": full_answer})


if __name__ == "__main__":
    try:
        chat_loop()
    except KeyboardInterrupt:
        print("\n\nПрограмма остановлена пользователем.")