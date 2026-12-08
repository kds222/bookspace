# bookspace

Система бронирования ресурсов для команд. Переговорные комнаты, рабочие места, парковки — с календарём, уведомлениями на почту и управлением участниками. Основной фокус проекта — backend-архитектура. Frontend сделан минимально функциональным, так как моя цель — backend-разработка.

## Стек

| Слой | Технологии |
|---|---|
| Фронтенд | React 18, Material UI, Vite |
| Auth-сервис | FastAPI, SQLAlchemy async, PostgreSQL, RS256 JWT |
| Booking-сервис | FastAPI, SQLAlchemy async, PostgreSQL, Redis |
| Очередь задач | Celery + Redis |
| Инфраструктура | Docker Compose |

## Архитектура

```
┌─────────────────────────────────────────────────────┐
│                     Browser                          │
│              http://localhost:3000                   │
└──────────────────────┬──────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────┐
│                  nginx (frontend)                    │
│   /auth/*  →  auth-service:8000                     │
│   /api/*   →  booking-service:8000                  │
└──────┬───────────────────────────┬──────────────────┘
       │                           │
┌──────▼──────┐             ┌──────▼──────┐
│auth-service │             │booking-     │
│   :8001     │◄────JWKS────│service :8000│
│  postgres   │             │  postgres   │
│  auth_db    │             │  booking_db │
└─────────────┘             └──────┬──────┘
                                   │
                        ┌──────────▼──────────┐
                        │  Redis + Celery      │
                        │  email notifications │
                        └─────────────────────┘
```

Сервисы изолированы по базам данных (Database-per-service). Booking-сервис валидирует JWT через JWKS-эндпоинт auth-сервиса — без shared secret.

## Быстрый старт

### 1. Клонировать репозиторий

```bash
git clone <repo-url>
cd bookspace
```

### 2. Сгенерировать RSA ключи

```bash
# Приватный ключ
openssl genrsa -out private.pem 2048

# Публичный ключ из приватного
openssl rsa -in private.pem -pubout -out public.pem

# Закодировать в base64 (однострочно — для .env)
base64 -w 0 private.pem   # → JWT_PRIVATE_KEY
base64 -w 0 public.pem    # → JWT_PUBLIC_KEY
```

### 3. Заполнить .env

Скопируй `.env.example` в `.env` и заполни:

```bash
cp .env.example .env
```

```dotenv
# Обязательные
JWT_PRIVATE_KEY=<base64 приватного ключа>
JWT_PUBLIC_KEY=<base64 публичного ключа>
SMTP_USER=your@gmail.com
SMTP_PASSWORD=xxxx xxxx xxxx xxxx   # App Password, не обычный пароль

# Опциональные (есть дефолты)
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
ALGORITHM=RS256
REDIS_URL=redis://redis_broker:6379/1
AUTH_DATABASE_URL=postgresql+asyncpg://postgres:postgres_pass@postgres_auth:5432/auth_db
BOOKING_DATABASE_URL=postgresql+asyncpg://postgres:postgres_pass@postgres_booking:5432/booking_db
AUTH_SERVICE_URL=http://auth-service:8000
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_FROM=your@gmail.com
```

> **Gmail App Password** — обычный пароль не подойдёт если включена двухфакторка.  
> Получить: [myaccount.google.com](https://myaccount.google.com) → Безопасность → Пароли приложений → Создать → скопировать 16 символов.

### 4. Запустить

```bash
docker compose --env-file .env up --build
```

При первом запуске автоматически:
- создаются все таблицы

Приложение доступно на [http://localhost:3000](http://localhost:3000)

| Сервис | URL |
|---|---|
| Фронтенд | http://localhost:3000 |
| Auth API docs | http://localhost:8001/docs |
| Booking API docs | http://localhost:8000/docs |

---

## Возможности

### Workspace
- Создать workspace, получить invite-код
- Вступить по коду
- Управление участниками (owner/admin могут удалять)

### Ресурсы
Типы: `room` (переговорная), `desk` (рабочее место), `parking`, `equipment`, `other`

### Бронирование
| Тип | Поля |
|---|---|
| Рабочее место | кто забронировал, время |
| Переговорная | организатор, участники, тема встречи, время |
| Парковка | кто забронировал, время |

- Защита от двойного бронирования через Redis-лок
- Уведомление всем участникам workspace на email при создании брони

### Календарь
Месячный вид с цветными метками броней по типу ресурса. Клик на день — детали.

### Мои брони
Все брони где пользователь организатор или участник, разделённые на предстоящие и прошедшие.

### Профиль
Имя, отдел, должность, интересы — редактируется в личном кабинете.

---

## Структура проекта

```
bookspace/
├── docker-compose.yml
├── .env.example
├── frontend/
│   ├── Dockerfile
│   ├── nginx.conf 
│   └── src/
│       └── App.jsx
├── auth-service/
│   ├── Dockerfile
│   └── app/
│       ├── main.py
│       ├── api/auth.py
│       ├── core/security.py
│       ├── models/user.py
│       └── schemas/user.py
└── booking-service/
    ├── Dockerfile
    └── app/
        ├── main.py
        ├── api/booking.py
        ├── core/security.py
        ├── models/booking_models.py
        ├── schemas/booking_schemas.py
        └── tasks.py  
```

---

## Разработка без Docker

```bash
# Auth-сервис
cd auth-service
uv sync
uv run uvicorn app.main:app --port 8001 --reload

# Booking-сервис
cd booking-service
uv sync
uv run uvicorn app.main:app --port 8000 --reload

# Celery worker
cd booking-service
uv run celery -A app.tasks.celery_app worker --loglevel=info

# Фронтенд (укажи localhost URL в src/App.jsx)
cd frontend
npm install
npm run dev
```

> При локальной разработке в `src/App.jsx` замени:
> ```js
> const AUTH_URL = "http://localhost:8001";
> const BOOK_URL = "http://localhost:8000";
> ```
