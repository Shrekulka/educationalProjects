[English](README.md) | [Русский](README_RUS.md) | **Українська**

# educationalProjects

Навчальні проєкти та вправи на C, C++ і Python. Практична та клієнтська робота знаходиться в репозиторії [tasks](https://github.com/Shrekulka/tasks); профіль автора — [Shrekulka](https://github.com/Shrekulka).

## Зміст

- [C: системне та мережеве програмування](#c-системне-та-мережеве-програмування)
- [C++: алгоритми та об'єктно-орієнтоване програмування](#c-алгоритми-та-обєктно-орієнтоване-програмування)
- [Python](#python)
- [Статус](#статус)

## C: системне та мережеве програмування

| Папка | Вміст |
| --- | --- |
| [Linux_kernel_modules](c/Linux_kernel_modules) | Завантажувані модулі ядра в Ubuntu: `hello-1..5` (init, exit, параметри, метадані), символьний пристрій з підрахунком читань, пристрій ioctl, `proc-1..4` на `seq_file`, модуль sysfs, мінімальна програма, проаналізована за допомогою gcc та strace |
| [UNIX_Professionalnoe_programmirovanie_3-e_izd_2018](c/UNIX_Professionalnoe_programmirovanie_3-e_izd_2018) | Вправи з книги У. Р. Стівенса *Advanced Programming in the UNIX Environment*: [directory_file_listing](c/UNIX_Professionalnoe_programmirovanie_3-e_izd_2018/directory_file_listing), клон `ls` на `opendir()` / `readdir()` |
| [getaddrinfo_example](c/network_programming/getaddrinfo_example) | Розв'язання хоста та порту для IPv4 та IPv6 через `getaddrinfo` |
| [reverse_socks5_proxy](c/network_programming/reverse_socks5_proxy) | Зворотний SOCKS5-проксі: сервер всередині обмеженої мережі відкриває вихідне TCP-з'єднання |
| [unix_network_development_applications](c/network_programming/unix_network_development_applications) | Код з книги Стівенса *UNIX Network Programming*: TCP-сервер часу та клієнти IPv4/IPv6, помічники для перетворення порядку байтів та IP, сокети, мультиплексування вводу-виводу (select, poll, epoll) |
| [Kernighan and Ritchie exercises](c/solutions_to_C_book_Exercises_Kernighan_Ritchie_3rd_Edition) | Сімнадцять вправ з розділу 1: ввід-вивід, згортання рядків, екранування, гістограми, таблиці температур, реверс рядків |

## C++: алгоритми та об'єктно-орієнтоване програмування

| Папка | Вміст |
| --- | --- |
| [TCPCommunication](c++/TCPCommunication) | TCP-клієнт та сервер на BSD-сокетах |
| [algorithms](c++/algorithms) | Реверс векторів з ітераторами STL; бульбашкове сортування (за зростанням, за спаданням, з прапором модифікації), сортування вставками з вимірюванням часу, швидке сортування |
| [arrays](c++/arrays) | Перемішування з перевіркою розподілу, пошук максимуму з `random_device`, унікальні випадкові числа в `std::set`, ручні динамічні масиви (`new[]`, копіювання, `delete[]`) з `mt19937` |
| [class](c++/class) | Однозв'язний список без STL, клас рядків на `char*` з глибоким копіюванням, патерни Decorator (замовлення кави) та Strategy (качка), `std::map` та `std::multimap`, матриця з перевантаженням операторів, Rule of Three, калькулятор на стеку, стек LIFO |
| [dynamic_programming](c++/dynamic_programming) | Підрахунок шляхів між вузлами DAG, максимальний шлях у трикутнику чисел |
| [lafore_task](c++/lafore_task) | Вправи з книги Р. Лафоре з ООП: основи класів, перевантаження операторів, константні методи, карткова гра, імперські міри, абстрактні класи та віртуальні функції |
| [struct](c++/struct) | Кільцева черга FIFO на ручній пам'яті, запис студента з валідацією |
| [tasks](c++/tasks) | Задачі на масиви, лексикографічне сортування, перевірка дужок за допомогою стеку, невеликі алгоритмічні задачі |

## Python

### AI та API

| Папка | Вміст |
| --- | --- |
| [ai](python/ai) | Генерація зображень за допомогою OpenAI API з JSON-логуванням; веб-скрапер, який підсумовує сторінки за допомогою OpenAI та експортує CSV для Google Ads; **[llm_langchain_portfolio](python/ai/llm_langchain_portfolio)** — 10 модулів, що порівнюють «сиру» реалізацію з LangChain/LangGraph (LCEL, агенти, RAG, MCP) |
| [api](python/api) | Перевірка e-mail через Hunter.io (клієнт та інтерактивна версія з історією SQLite), OAuth-потік для Artsy.net, термінальний дослідник numbersapi.com |
| [ip](python/ip) | Пошук IP через ip-api.com з інтерактивною картою Folium |

### Telegram-боти

| Папка | Вміст |
| --- | --- |
| [aiogram_2](python/bots/aiogram_2) | Генератор чек-листів на aiogram 2.25 та OpenAI, модульний шаблон бота, inline-клавіатури |
| [aiogram_3](python/bots/aiogram_3) | Вісімнадцять ботів: [FSM-анкета](python/bots/aiogram_3/form_filling_bot_fsm), [гра морський бій](python/bots/aiogram_3/naval_combat_game) (inline-сітка 8x8, FSM, SQLite), [middleware](python/bots/aiogram_3/middleware_example_bot) (логування, тротлінг, ролі), [читалка книг](python/bots/aiogram_3/telegram_bot_book) (пагінація, закладки), фабрики callback-даних, редагування повідомлень, форматування, ехо-боти, ігри на вгадування |
| [kitties_bot](python/bots/kitties_bot) | Випадкові фото котів та собак з публічних API |
| [telegram_bot_project_skeleton](python/bots/telegram_bot_project_skeleton) | Шаблон проєкту: структура, dotenv, команди за замовчуванням |
| [youTube_video_search_bot](python/bots/youTube_video_search_bot) | aiohttp + YouTube Data API v3 |

### Веб-фреймворки та сервіси

| Папка | Вміст |
| --- | --- |
| [django](python/django) | Блог/CMS з автентифікацією, CKEditor, Docker, Redis та Nginx; конвертер валют з історією; книжковий магазин (в розробці); портал фільмів; портал гороскопів; сайт-портфоліо |
| [fast_api](python/fast_api) | Менеджер постів з Pydantic, SQLAlchemy та Alembic; сумаризатор на LangChain; вісім швидких мікросервісів; обробка тексту NLTK |
| [flask](python/flask) | SQLAlchemy з міграціями, сесійна автентифікація, успадкування Jinja2 та кастомні сторінки помилок |
| [grpc](python/grpc) | Унарні, серверні, клієнтські та двонаправлені потокові сервіси; книжковий магазин на gRPC |

### Парсинг, дані та файли

| Папка | Вміст |
| --- | --- |
| [scraper](python/scraper) | Instaloader, парсер каталогу на Selenium, Requests + BeautifulSoup (синхронний та багатопотоковий), павук Scrapy, скрипт входу на Selenium, сім задач XML/HTML |
| [spreadsheets](python/spreadsheets) | Задачі openpyxl та Pandas, Telegram-бот, що парсить списки телефонів з Excel, відновлення зарплатної відомості з ZIP-архівів |
| [BD](python/BD) | SQLite: CRUD з контекстними менеджерами, агрегація та групування |
| [CSV_JSON_text_file_formats](python/CSV_JSON_text_file_formats) | Аналіз набору даних Chicago Crimes |
| [text](python/text) | Сумаризація TextRank, заміна шрифтів .docx на рукописні |

### Безпека та мережі

| Папка | Вміст |
| --- | --- |
| [black_hat_python](python/black_hat_python) | Вправи з *Black Hat Python*: клон netcat, ARP/ICMP-сканер, TCP та UDP-клієнти, TCP-проксі з hexdump, багатопотоковий TCP-сервер |
| [encrypt_and_decrypt](python/encrypt_and_decrypt) | Менеджер паролів SQLite, шифрування PDF, рекурсивне шифрування папок AES-256, стеганографія в PNG |
| [web](python/web) | DNS-проксі з чорними списками, асинхронний сканер TCP-портів |

### Медіа, криптовалюти та основи мови

| Папка | Вміст |
| --- | --- |
| [audio_and_text](python/audio_and_text) | Синтез мовлення, розпізнавання мовлення, порівняння моделей Whisper |
| [photo](python/photo) | Накладання тексту Pillow, OCR з pytesseract |
| [video_generation](python/video_generation) | Генерація Reels/Shorts за допомогою moviepy та YAML-конфігу |
| [pyplot_graphics](python/pyplot_graphics) | Графіки Matplotlib |
| [crypto_world](python/crypto_world) | Бот міжбіржового арбітражу (FastAPI, aiogram, CCXT), торговий бот YoBit (Docker, SQLAlchemy, Alembic) |
| [class](python/class) | Вправи з ООП: перевірки успадкування, скарбничка, мультивалютний гаманець, поліморфізм, кастомні ітератори та класи списків, міксин логування |
| [console_utilities](python/console_utilities) | Невеликі консольні програми: `guess_the_card_game` (консольна гра на вгадування карт), `human_body_mass_index` (калькулятор ІМТ), `numeric_data_file_analyzer` (статистика для великих файлів) |

## Статус

У деяких папках досі немає власних README. Список відстежується в [issue](https://github.com/Shrekulka/educationalProjects/issues/1).