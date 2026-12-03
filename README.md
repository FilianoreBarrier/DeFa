# DeFa — Backend E-commerce & Delivery Platform

Асинхронный высоконагруженный REST API сервис для платформы доставки и электронной коммерции с демонстрационным SPA-фронтендом на **Vue 3**, обратным проксированием через **Nginx**, кэшированием и хранением сессий в **Redis**, фоновой обработкой задач через **Celery + RabbitMQ**, автоматическим CI-тестированием и подтвержденной оптимизацией производительности под нагрузкой.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![RabbitMQ](https://img.shields.io/badge/RabbitMQ-broker-FF6600?logo=rabbitmq&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-workers-37814A?logo=celery&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)

---

## ✨ Основной функционал

- **Аутентификация и безопасность:**
  * Регистрация и авторизация пользователей с использованием **JWT (JSON Web Tokens)**.
  * Неблокирующее асинхронное хэширование паролей (`bcrypt` вынесен в `run_in_threadpool` без блокировки Event Loop).
  * Система инвалидации токенов при выходе из аккаунта (**Token Blacklist**).
  * Ролевая модель доступа (`buyer`, `seller`).
- **Каталог и товары:**
  * Управление карточками товаров и категориями (создание и редактирование доступно для роли `seller`).
  * Валидация входящих и исходящих данных через **Pydantic v2**.
- **Корзина покупок (Redis):**
  * Высокоскоростное хранение корзины в **Redis** с привязкой к пользователю.
  * Добавление, обновление количества и удаление позиций, динамический расчет итоговой стоимости.
- **Управление заказами:**
  * Атомарное оформление заказа из корзины в рамках единой транзакции БД с автоматической очисткой корзины в Redis.
  * Просмотр истории заказов пользователя с жадной подгрузкой позиций (`selectinload`).
  * Управление статусами заказа (`Unpaid`, `Paid`, `Processing`, `Shipped`, `Delivered`, `Cancelled`).
- **Фоновые задачи (Celery + RabbitMQ):**
  * Тяжёлые и не критичные к времени ответа операции (например, уведомления, пост-обработка заказов) выносятся из HTTP-запроса в очередь и выполняются отдельными воркерами.
  * **RabbitMQ** — брокер сообщений, **Redis** — backend для хранения результатов задач.
  * API отвечает клиенту сразу, не дожидаясь завершения фоновой работы.
- **Веб-интерфейс и API Inspector (Vue 3 + Nginx):**
  * Легкий SPA-фронтенд на Vue 3 (Composition API) с панелью покупателя, кабинетом продавца и встроенным **API Inspector** для просмотра сырых JSON-ответов и HTTP-статусов в реальном времени.

---

## 🛠 Технологический стек

- **Backend:** Python 3.11+, FastAPI, Uvicorn (Multi-worker)
- **База данных и кэш:** PostgreSQL 15, SQLAlchemy 2.0 (Async), `asyncpg`, Alembic, Redis 7
- **Очереди и фоновые задачи:** Celery, RabbitMQ (брокер), Redis (result backend)
- **Frontend & Proxy:** Vue 3 (Composition API), Tailwind CSS, Nginx (Reverse Proxy)
- **Безопасность и валидация:** Pydantic v2, PyJWT, Bcrypt
- **Тестирование и QA:** Pytest, Pytest-Asyncio, Locust (Load & Stress testing)
- **DevOps & CI/CD:** Docker, Docker Compose, GitHub Actions

---

## 🏗 Архитектура

```
                    ┌──────────────┐
   Browser ───────► │    Nginx     │  статика Vue 3 + проксирование /api/
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐        ┌──────────────┐
                    │   FastAPI    │◄──────►│  PostgreSQL  │
                    │ (4 workers)  │        └──────────────┘
                    └───┬──────┬───┘
         кэш, корзина,  │      │ publish задач
         blacklist      │      │
                 ┌──────▼──┐ ┌─▼────────────┐   consume   ┌────────────────┐
                 │  Redis  │ │   RabbitMQ   │────────────►│ Celery workers │
                 └──────▲──┘ └──────────────┘             └───────┬────────┘
                        │             результаты задач            │
                        └─────────────────────────────────────────┘
```

| Компонент | Роль |
| --- | --- |
| **Nginx** | Раздача SPA и reverse proxy для `/api/` |
| **FastAPI** | Асинхронный REST API, бизнес-логика |
| **PostgreSQL** | Основное хранилище (пользователи, товары, заказы) |
| **Redis** | Корзина, Token Blacklist, кэш, result backend для Celery |
| **RabbitMQ** | Брокер сообщений: очередь фоновых задач |
| **Celery** | Воркеры, выполняющие задачи из очереди независимо от API |

---

## 📂 Структура проекта

```
defa/
├── .github/
│   └── workflows/            # CI/CD пайплайн GitHub Actions (автозапуск Pytest)
├── backend/
│   ├── alembic/              # Миграции базы данных
│   ├── app/
│   │   ├── core/             # Конфигурация, пул подключений БД, async-безопасность, исключения
│   │   ├── models/           # ORM-модели SQLAlchemy (User, Product, Order, TokenBlackList)
│   │   ├── repositories/     # Слой доступа к данным (Repository Pattern)
│   │   ├── routes/           # Эндпоинты API (версионирование /api/v1)
│   │   ├── schemas/          # Pydantic-схемы валидации запросов и ответов
│   │   ├── services/         # Бизнес-логика приложения (Service Layer)
│   │   └── tasks/            # Celery-приложение и фоновые задачи
│   ├── tests/                # Интеграционные и unit-тесты (Pytest)
│   ├── Dockerfile            # Образ FastAPI-приложения и Celery worker
│   └── requirements.txt      # Зависимости Python
├── frontend/
│   ├── index.html            # SPA-интерфейс на Vue 3 + панель API Inspector
│   └── app.js                # Логика работы с JWT и запросами к API
├── nginx/
│   └── Dockerfile            # Конфигурация Reverse Proxy (статика + проксирование /api/)
├── docs/
│   └── load-test.png         # Скриншоты Locust и RabbitMQ Management во время теста
├── docker-compose.yml        # Оркестрация сервисов (db, redis, rabbitmq, backend, celery_worker, nginx)
├── locustfile.py             # Сценарии нагрузочного тестирования (Locust)
└── .gitignore
```

---

## 🚀 Быстрый запуск через Docker Compose (Рекомендуемый)

Весь стек (PostgreSQL, Redis, RabbitMQ, FastAPI на 4 воркерах, Celery worker, Nginx и Vue-фронтенд) поднимается одной командой.

### 1. Клонирование репозитория

```bash
git clone https://github.com/FilianoreBarrier/DeFa
cd DeFa
```

### 2. Настройка переменных окружения

Создайте файл `.env` в корне проекта (рядом с `docker-compose.yml`), а также `backend/.env`:

```env
# PostgreSQL
POSTGRES_PASSWORD=your_secure_password
DATABASE_URL=postgresql+asyncpg://postgres:your_secure_password@db:5432/postgres

# Redis (кэш, корзина, blacklist)
REDIS_URL=redis://redis:6379/0

# JWT
SECRET_KEY=your_super_secret_jwt_key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# RabbitMQ + Celery
RABBITMQ_DEFAULT_USER=defa
RABBITMQ_DEFAULT_PASS=your_rabbit_password
CELERY_BROKER_URL=amqp://defa:your_rabbit_password@rabbitmq:5672//
CELERY_RESULT_BACKEND=redis://redis:6379/1
```

### 3. Сборка и запуск контейнеров

```bash
docker-compose up -d --build
```

*(При запуске контейнера `backend` миграции Alembic применяются автоматически, Celery worker стартует после готовности RabbitMQ и Redis).*

### 4. Доступ к сервисам

| Сервис | URL |
| --- | --- |
| Веб-интерфейс (Vue 3 SPA) | `http://localhost` |
| Swagger UI | `http://localhost/docs` (или напрямую `http://localhost:8001/docs`) |
| ReDoc | `http://localhost/redoc` |
| OpenAPI JSON | `http://localhost/openapi.json` |
| RabbitMQ Management | `http://localhost:15672` |

> ⚠️ Для RabbitMQ Management используйте логин и пароль из `.env`. Не оставляйте `guest/guest` и не публикуйте порт `15672` наружу в production.

### 5. Полезные команды

```bash
# Логи Celery-воркера
docker-compose logs -f celery_worker

# Масштабирование воркеров
docker-compose up -d --scale celery_worker=3

# Состояние очередей (внутри контейнера RabbitMQ)
docker-compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged
```

---

## 🐇 Celery + RabbitMQ + Redis

Фоновые и отложенные задачи вынесены из цикла обработки HTTP-запросов, чтобы время ответа API не зависело от длительности побочной работы.

**Как это работает (на примере 40-минутного таймера подтверждения заказа):**

1. При создании заказа FastAPI записывает TTL-таймер в **Redis** (`order_deadline:{id}`) и публикует отложенную задачу в **RabbitMQ** (`task.apply_async(..., countdown=2400)`), сразу возвращая ответ клиенту.
2. Продавцы независимо подтверждают или отклоняют свои позиции в заказе под распределённой блокировкой **Redis** (`redis.lock`), исключающей гонку данных (race condition).
3. По истечении 40 минут **Celery worker** забирает задачу из очереди, переводит неподтверждённые позиции в `Rejected`, пересчитывает состав и сумму заказа (`Changed` / `Cancelled`) и подтверждает выполнение (`ack`).
4. **Redis** параллельно используется для хранения корзины, таймеров обратного отсчёта и результатов задач (result backend).

**Почему именно такая связка:**

- **RabbitMQ** гарантирует доставку отложенных и фоновых сообщений (подтверждения `ack`, повторная доставка при падении воркера) — подходит в роли надёжного брокера.
- **Redis** даёт минимальную задержку для кэша, TTL-таймеров и распределённых блокировок (`Lock`).
- Воркеры масштабируются независимо от API (`--scale celery_worker=N`).

**Запуск воркера вручную (без Docker):**

```bash
cd backend
celery -A app.tasks.celery_app worker --loglevel=info --concurrency=4
```

---

## 🧪 Тестирование и CI/CD

### Интеграционные тесты (Pytest)

В проекте реализовано покрытие репозиториев, сервисов, авторизации и работы с Redis с использованием изолированных фикстур. При каждом `push` в ветку `master` автоматически запускается пайплайн **GitHub Actions**.

Локальный запуск тестов:

```bash
cd backend
pytest -v
```

### Нагрузочное тестирование и оптимизация (Locust)

Было проведено нагрузочное и стресс-тестирование (`locustfile.py`) со смешанным профилем нагрузки (чтение каталога + регистрация пользователей с хэшированием паролей + постановка фоновых задач в очередь). Во время теста мониторились метрики Locust и RabbitMQ Management.

**Результаты оптимизации при 100 одновременных виртуальных пользователях (100 VU):**

| Метрика                          | До оптимизации (1 worker, sync bcrypt) | После оптимизации (4 workers, async threadpool, DB pool) | Улучшение     |
| -------------------------------- | -------------------------------------- | -------------------------------------------------------- | ------------- |
| **Пропускная способность (RPS)** | 15 – 18 req/s                          | **62 – 65 req/s**                                        | **×3.8 раза** |
| **Медианное время ответа (p50)** | 3 500 – 5 000 мс                       | **~20 мс**                                               | **×200 раз**  |
| **95-й перцентиль (p95)**        | 12 000 – 14 000 мс                     | **300 – 400 мс**                                         | **×30 раз**   |
| **Процент ошибок (Failures)**    | 0%                                     | **0%**                                                   | Стабильно     |

![Locust и RabbitMQ во время нагрузочного теста](docs/load-test.png)

**Что видно на графиках (сессия от 02.12.2026):**

- **Locust:** после разгона до 100 пользователей RPS стабилизируется на уровне **~65–67 req/s**, `Failures/s` остаётся **0** на протяжении всего теста. Кратковременный всплеск p95 до ~800 мс наблюдается только в момент ramp-up (прогрев пулов соединений и воркеров), затем время ответа держится на низком уровне.
- **RabbitMQ Management:** скорость публикации (**Publish**) и доставки (**Deliver**) сбалансирована и составляет **~22 msg/s**, подтверждения потребителей (**Consumer ack**) — **~23 msg/s**, то есть воркеры успевают обрабатывать поток без накопления очереди. Состояние кластера: 7 соединений, 9 каналов, 11 обменников, 3 очереди, 3 потребителя.
- Количество сообщений в состоянии `Ready` остаётся **0** — очередь не растёт и сообщения не простаивают в ожидании воркера.

- **Точка отказа (Break-Point / Stress Test):** система стабильно выдерживает до **~2 300 одновременных активных пользователей** на одной локальной ноде без деградации при рабочей нагрузке.

**Запуск нагрузочного теста локально:**

```bash
pip install locust
locust -f locustfile.py --host=http://localhost
# Веб-интерфейс Locust откроется по адресу http://localhost:8089
```

Рекомендуемые параметры для воспроизведения результатов: **100 users**, **spawn rate 10–20 users/s**, длительность **10–15 минут**. Параллельно откройте RabbitMQ Management (`http://localhost:15672`) и следите за разделами *Overview → Message rates* и *Queues*.

---

## 🗺 Roadmap

- [ ] Retry-политики и dead-letter очередь для упавших Celery-задач
- [ ] Мониторинг Celery через Flower
- [ ] Метрики Prometheus + Grafana
- [ ] Нагрузочные тесты в CI

---
