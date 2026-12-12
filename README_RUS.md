[English](README.md) | **Русский** | [Українська](README_UKR.md)

# educationalProjects

Учебные проекты и упражнения на C, C++ и Python. Практическая и клиентская работа находится в репозитории [tasks](https://github.com/Shrekulka/tasks); профиль автора — [Shrekulka](https://github.com/Shrekulka).

## Содержание

- [C: системное и сетевое программирование](#c-системное-и-сетевое-программирование)
- [C++: алгоритмы и объектно-ориентированное программирование](#c-алгоритмы-и-объектно-ориентированное-программирование)
- [Python](#python)
- [Статус](#статус)  

## C: системное и сетевое программирование

| Папка | Содержание |
| --- | --- |
| [Linux_kernel_modules](c/Linux_kernel_modules) | Загружаемые модули ядра в Ubuntu: `hello-1..5` (init, exit, параметры, метаданные), символьное устройство с подсчетом чтений, устройство ioctl, `proc-1..4` на `seq_file`, модуль sysfs, минимальная программа, проанализированная с помощью gcc и strace |
| [UNIX_Professionalnoe_programmirovanie_3-e_izd_2018](c/UNIX_Professionalnoe_programmirovanie_3-e_izd_2018) | Упражнения из книги У. Р. Стивенса *Advanced Programming in the UNIX Environment*: [directory_file_listing](c/UNIX_Professionalnoe_programmirovanie_3-e_izd_2018/directory_file_listing), клон `ls` на `opendir()` / `readdir()` |
| [getaddrinfo_example](c/network_programming/getaddrinfo_example) | Разрешение хоста и порта для IPv4 и IPv6 через `getaddrinfo` |
| [reverse_socks5_proxy](c/network_programming/reverse_socks5_proxy) | Обратный SOCKS5-прокси: сервер внутри ограниченной сети открывает исходящее TCP-соединение |
| [unix_network_development_applications](c/network_programming/unix_network_development_applications) | Код из книги Стивенса *UNIX Network Programming*: TCP-сервер времени и клиенты IPv4/IPv6, помощники для преобразования порядка байтов и IP, сокеты, мультиплексирование ввода-вывода (select, poll, epoll) |
| [Kernighan and Ritchie exercises](c/solutions_to_C_book_Exercises_Kernighan_Ritchie_3rd_Edition) | Семнадцать упражнений из главы 1: ввод-вывод, сворачивание строк, экранирование, гистограммы, таблицы температур, реверс строк |

## C++: алгоритмы и объектно-ориентированное программирование

| Папка | Содержание |
| --- | --- |
| [TCPCommunication](c++/TCPCommunication) | TCP-клиент и сервер на BSD-сокетах |
| [algorithms](c++/algorithms) | Реверс векторов с итераторами STL; пузырьковая сортировка (по возрастанию, по убыванию, с флагом модификации), сортировка вставками с замером времени, быстрая сортировка |
| [arrays](c++/arrays) | Перемешивание с проверкой распределения, поиск максимума с `random_device`, уникальные случайные числа в `std::set`, ручные динамические массивы (`new[]`, копирование, `delete[]`) с `mt19937` |
| [class](c++/class) | Односвязный список без STL, класс строк на `char*` с глубоким копированием, паттерны Decorator (заказы кофе) и Strategy (утка), `std::map` и `std::multimap`, матрица с перегрузкой операторов, Rule of Three, калькулятор на стеке, стек LIFO |
| [dynamic_programming](c++/dynamic_programming) | Подсчет путей между узлами DAG, максимальный путь в треугольнике чисел |
| [lafore_task](c++/lafore_task) | Упражнения из книги Р. Лафоре по ООП: основы классов, перегрузка операторов, константные методы, карточная игра, имперские меры, абстрактные классы и виртуальные функции |
| [struct](c++/struct) | Кольцевая очередь FIFO на ручной памяти, запись студента с валидацией |
| [tasks](c++/tasks) | Задачи на массивы, лексикографическая сортировка, проверка скобок с помощью стека, небольшие алгоритмические задачи |

## Python

### AI и API

| Папка | Содержание |
| --- | --- |
| [ai](python/ai) | Генерация изображений с помощью OpenAI API с JSON-логированием; веб-скрапер, который суммирует страницы с помощью OpenAI и экспортирует CSV для Google Ads; **[llm_langchain_portfolio](python/ai/llm_langchain_portfolio)** — 10 модулей, сравнивающих «сырую» реализацию с LangChain/LangGraph (LCEL, агенты, RAG, MCP) |
| [api](python/api) | Проверка e-mail через Hunter.io (клиент и интерактивная версия с историей SQLite), OAuth-поток для Artsy.net, терминальный исследователь numbersapi.com |
| [ip](python/ip) | Поиск IP через ip-api.com с интерактивной картой Folium |

### Telegram-боты

| Папка | Содержание |
| --- | --- |
| [aiogram_2](python/bots/aiogram_2) | Генератор чек-листов на aiogram 2.25 и OpenAI, модульный шаблон бота, inline-клавиатуры |
| [aiogram_3](python/bots/aiogram_3) | Восемнадцать ботов: [FSM-анкета](python/bots/aiogram_3/form_filling_bot_fsm), [игра морской бой](python/bots/aiogram_3/naval_combat_game) (inline-сетка 8x8, FSM, SQLite), [middleware](python/bots/aiogram_3/middleware_example_bot) (логирование, троттлинг, роли), [читалка книг](python/bots/aiogram_3/telegram_bot_book) (пагинация, закладки), фабрики callback-данных, редактирование сообщений, форматирование, эхо-боты, игры на угадывание |
| [kitties_bot](python/bots/kitties_bot) | Случайные фото кошек и собак из публичных API |
| [telegram_bot_project_skeleton](python/bots/telegram_bot_project_skeleton) | Шаблон проекта: структура, dotenv, команды по умолчанию |
| [youTube_video_search_bot](python/bots/youTube_video_search_bot) | aiohttp + YouTube Data API v3 |

### Веб-фреймворки и сервисы

| Папка | Содержание |
| --- | --- |
| [django](python/django) | Блог/CMS с аутентификацией, CKEditor, Docker, Redis и Nginx; конвертер валют с историей; книжный магазин (в разработке); портал фильмов; портал гороскопов; сайт-портфолио |
| [fast_api](python/fast_api) | Менеджер постов с Pydantic, SQLAlchemy и Alembic; суммаризатор на LangChain; восемь быстрых микросервисов; обработка текста NLTK |
| [flask](python/flask) | SQLAlchemy с миграциями, сессионная аутентификация, наследование Jinja2 и кастомные страницы ошибок |
| [grpc](python/grpc) | Унарные, серверные, клиентские и двунаправленные потоковые сервисы; книжный магазин на gRPC |

### Парсинг, данные и файлы

| Папка | Содержание |
| --- | --- |
| [scraper](python/scraper) | Instaloader, парсер каталога на Selenium, Requests + BeautifulSoup (синхронный и многопоточный), паук Scrapy, скрипт входа на Selenium, семь задач XML/HTML |
| [spreadsheets](python/spreadsheets) | Задачи openpyxl и Pandas, Telegram-бот, парсящий списки телефонов из Excel, восстановление зарплатной ведомости из ZIP-архивов |
| [BD](python/BD) | SQLite: CRUD с контекстными менеджерами, агрегация и группировка |
| [CSV_JSON_text_file_formats](python/CSV_JSON_text_file_formats) | Анализ набора данных Chicago Crimes |
| [text](python/text) | Суммаризация TextRank, замена шрифтов .docx на рукописные |

### Безопасность и сети

| Папка | Содержание |
| --- | --- |
| [black_hat_python](python/black_hat_python) | Упражнения из *Black Hat Python*: клон netcat, ARP/ICMP-сканер, TCP и UDP-клиенты, TCP-прокси с hexdump, многопоточный TCP-сервер |
| [encrypt_and_decrypt](python/encrypt_and_decrypt) | Менеджер паролей SQLite, шифрование PDF, рекурсивное шифрование папок AES-256, стеганография в PNG |
| [web](python/web) | DNS-прокси с черными списками, асинхронный сканер TCP-портов |

### Медиа, криптовалюты и основы языка

| Папка | Содержание |
| --- | --- |
| [audio_and_text](python/audio_and_text) | Синтез речи, распознавание речи, сравнение моделей Whisper |
| [photo](python/photo) | Наложение текста Pillow, OCR с pytesseract |
| [video_generation](python/video_generation) | Генерация Reels/Shorts с помощью moviepy и YAML-конфига |
| [pyplot_graphics](python/pyplot_graphics) | Графики Matplotlib |
| [crypto_world](python/crypto_world) | Бот межбиржевого арбитража (FastAPI, aiogram, CCXT), торговый бот YoBit (Docker, SQLAlchemy, Alembic) |
| [class](python/class) | Упражнения по ООП: проверки наследования, копилка, мультивалютный кошелёк, полиморфизм, кастомные итераторы и классы списков, миксин логирования |
| [console_utilities](python/console_utilities) | Небольшие консольные программы: `guess_the_card_game` (консольная игра на угадывание карт), `human_body_mass_index` (калькулятор ИМТ), `numeric_data_file_analyzer` (статистика для больших файлов) |

## Статус

В некоторых папках до сих пор нет собственных README. Список отслеживается в [issue](https://github.com/Shrekulka/educationalProjects/issues/1).