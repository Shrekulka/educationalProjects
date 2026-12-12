**English** | [Русский](README_RUS.md) | [Українська](README_UKR.md)

# educationalProjects

Study projects and exercises in C, C++ and Python. Practical and client work lives in [tasks](https://github.com/Shrekulka/tasks); the author profile is [Shrekulka](https://github.com/Shrekulka).

## Contents

- [C: systems and network programming](#c-systems-and-network-programming)
- [C++: algorithms and object-oriented programming](#c-algorithms-and-object-oriented-programming)
- [Python](#python)
- [Status](#status)

## C: systems and network programming

| Folder | Contents |
| --- | --- |
| [Linux_kernel_modules](c/Linux_kernel_modules) | Loadable kernel modules on Ubuntu: `hello-1..5` (init, exit, parameters, metadata), a character device that counts reads, an ioctl device, `proc-1..4` on `seq_file`, a sysfs module, a minimal program analyzed with gcc and strace |
| [UNIX_Professionalnoe_programmirovanie_3-e_izd_2018](c/UNIX_Professionalnoe_programmirovanie_3-e_izd_2018) | Exercises from W. R. Stevens' *Advanced Programming in the UNIX Environment*: [directory_file_listing](c/UNIX_Professionalnoe_programmirovanie_3-e_izd_2018/directory_file_listing), an `ls` clone on `opendir()` / `readdir()` |
| [getaddrinfo_example](c/network_programming/getaddrinfo_example) | Host and port resolution for IPv4 and IPv6 through `getaddrinfo` |
| [reverse_socks5_proxy](c/network_programming/reverse_socks5_proxy) | Reverse SOCKS5 proxy: the server inside a restricted network opens the outbound TCP connection |
| [unix_network_development_applications](c/network_programming/unix_network_development_applications) | Code from Stevens' *UNIX Network Programming*: TCP time server and IPv4/IPv6 clients, byte order and IP conversion helpers, sockets, I/O multiplexing (select, poll, epoll) |
| [Kernighan and Ritchie exercises](c/solutions_to_C_book_Exercises_Kernighan_Ritchie_3rd_Edition) | Seventeen chapter 1 exercises: I/O, line folding, escape characters, histograms, temperature tables, string reversal |

## C++: algorithms and object-oriented programming

| Folder | Contents |
| --- | --- |
| [TCPCommunication](c++/TCPCommunication) | TCP client and server on BSD sockets |
| [algorithms](c++/algorithms) | Reversing vectors with STL iterators; bubble sort (ascending, descending, with a modification flag), insertion sort with timing, quick sort |
| [arrays](c++/arrays) | Shuffling with a distribution check, maximum search with `random_device`, unique random numbers in `std::set`, manual dynamic arrays (`new[]`, copy, `delete[]`) with `mt19937` |
| [class](c++/class) | Singly linked list without STL, `char*` string class with deep copy, Decorator (coffee orders) and Strategy (duck) patterns, `std::map` and `std::multimap`, matrix with overloaded operators, Rule of Three, stack calculator, LIFO stack |
| [dynamic_programming](c++/dynamic_programming) | Counting paths between nodes of a DAG, maximum path in a number triangle |
| [lafore_task](c++/lafore_task) | Exercises from R. Lafore's OOP book: class basics, operator overloading, const methods, a card game, imperial measures, abstract classes and virtual functions |
| [struct](c++/struct) | Circular FIFO queue on manual memory, student record with validation |
| [tasks](c++/tasks) | Array challenges, lexicographic sorting, bracket validation with a stack, small algorithmic tasks |

## Python

### AI and APIs

| Folder | Contents |
| --- | --- |
| [ai](python/ai) | Image generation with the OpenAI API with JSON logging; a web crawler that summarizes pages with OpenAI and exports Google Ads CSV; **[llm_langchain_portfolio](python/ai/llm_langchain_portfolio)** — 10 modules comparing raw implementation vs LangChain/LangGraph (LCEL, agents, RAG, MCP) |
| [api](python/api) | Hunter.io e-mail verification (client and an interactive version with SQLite history), OAuth flow for Artsy.net, a terminal explorer for numbersapi.com |
| [ip](python/ip) | IP lookup through ip-api.com with an interactive Folium map |

### Telegram bots

| Folder | Contents |
| --- | --- |
| [aiogram_2](python/bots/aiogram_2) | Checklist generator on aiogram 2.25 and OpenAI, a modular bot template, inline keyboards |
| [aiogram_3](python/bots/aiogram_3) | Eighteen bots: [FSM questionnaire](python/bots/aiogram_3/form_filling_bot_fsm), [naval combat game](python/bots/aiogram_3/naval_combat_game) (inline 8x8 grid, FSM, SQLite), [middlewares](python/bots/aiogram_3/middleware_example_bot) (logging, throttling, roles), [book reader](python/bots/aiogram_3/telegram_bot_book) (pagination, bookmarks), callback data factories, message editing, formatting, echo bots, guessing games |
| [kitties_bot](python/bots/kitties_bot) | Random cat and dog pictures from public APIs |
| [telegram_bot_project_skeleton](python/bots/telegram_bot_project_skeleton) | Project template: layout, dotenv, default commands |
| [youTube_video_search_bot](python/bots/youTube_video_search_bot) | aiohttp + YouTube Data API v3 |

### Web frameworks and services

| Folder | Contents |
| --- | --- |
| [django](python/django) | Blog/CMS with authentication, CKEditor, Docker, Redis and Nginx; currency converter with history; bookstore (in progress); movie portal; horoscope portal; portfolio site |
| [fast_api](python/fast_api) | Post manager with Pydantic, SQLAlchemy and Alembic; LangChain summarizer; eight quick-start microservices; NLTK text processing |
| [flask](python/flask) | SQLAlchemy with migrations, session authentication, Jinja2 inheritance and custom error pages |
| [grpc](python/grpc) | Unary, server-streaming, client-streaming and bidirectional services; a bookstore over gRPC |

### Scraping, data and files

| Folder | Contents |
| --- | --- |
| [scraper](python/scraper) | Instaloader, Selenium catalog parser, Requests + BeautifulSoup (sync and threaded), Scrapy spider, Selenium login script, seven XML/HTML tasks |
| [spreadsheets](python/spreadsheets) | openpyxl and Pandas tasks, a Telegram bot that parses phone lists from Excel, payroll recovery from ZIP archives |
| [BD](python/BD) | SQLite: CRUD with context managers, aggregation and grouping |
| [CSV_JSON_text_file_formats](python/CSV_JSON_text_file_formats) | Analysis of the Chicago Crimes dataset |
| [text](python/text) | TextRank summarization, replacing .docx fonts with handwriting |

### Security and networking

| Folder | Contents |
| --- | --- |
| [black_hat_python](python/black_hat_python) | Exercises from *Black Hat Python*: netcat clone, ARP/ICMP scanner, TCP and UDP clients, TCP proxy with hexdump, threaded TCP server |
| [encrypt_and_decrypt](python/encrypt_and_decrypt) | SQLite password manager, PDF encryption, recursive AES-256 folder encryption, steganography in PNG |
| [web](python/web) | DNS proxy with blacklists, asynchronous TCP port scanner |

### Media, crypto and language basics

| Folder | Contents |
| --- | --- |
| [audio_and_text](python/audio_and_text) | Text to speech, speech recognition, Whisper model comparison |
| [photo](python/photo) | Pillow text overlay, OCR with pytesseract |
| [video_generation](python/video_generation) | Reels/Shorts generation with moviepy and a YAML config |
| [pyplot_graphics](python/pyplot_graphics) | Matplotlib plots |
| [crypto_world](python/crypto_world) | Inter-exchange arbitrage bot (FastAPI, aiogram, CCXT), YoBit trading bot (Docker, SQLAlchemy, Alembic) |
| [class](python/class) | OOP exercises: inheritance checks, piggy bank, multi-currency wallet, polymorphism, custom iterators and list classes, logging mixin |
| [console_utilities](python/console_utilities) | Small command-line programs: `guess_the_card_game` (console card guessing), `human_body_mass_index` (BMI calculator), `numeric_data_file_analyzer` (statistics for large files) |

## Status

Some folders still have no README of their own. The list is tracked in an [issue](https://github.com/Shrekulka/educationalProjects/issues/1).