# Off — Personal Finance API

A multi-user personal finance REST API built with Django 5, JWT auth, Stripe subscriptions, account/credit-card management, transactions with installments, and async report exports.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Web framework | Django 5 |
| Database | PostgreSQL 16 |
| Env vars | django-environ |
| REST API | djangorestframework |
| Auth | djangorestframework-simplejwt |
| API docs | drf-spectacular (Swagger) |
| Billing | Stripe |
| Task queue | Celery 5 + Redis |
| Report exports | openpyxl, reportlab, boto3 (S3) |
| Package manager | uv |
| Testing | pytest-django + factory-boy |

---

## Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (`pip install uv` or `brew install uv`)
- Docker & Docker Compose (for PostgreSQL + Redis)

---

## Quick Start (local dev)

### 1. Install dependencies

```bash
uv sync
```

### 2. Set up environment variables

```bash
cp .env.example .env
```

Generate the required keys and paste them into `.env`:

```bash
# Django secret key
uv run python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

### 3. Start dependency services

```bash
docker compose up db redis -d
```

| Service | Image | Host Port |
|---|---|---|
| PostgreSQL | `postgres:16-alpine` | `5433` |
| Redis | `redis:7-alpine` | `6380` |

### 4. Run migrations

```bash
uv run python manage.py migrate
```

### 5. Create a superuser

```bash
uv run python manage.py createsuperuser
```

### 6. Start the dev server

```bash
uv run python manage.py runserver
```

### 7. Start the Celery worker (separate terminal)

```bash
uv run celery -A off worker -l info
```

---

## Running Tests

Tests use **SQLite in-memory** and **in-memory Celery** — no Docker needed.

```bash
# Run all tests
uv run pytest tests/ -v

# Run a specific app
uv run pytest tests/test_users.py -v
uv run pytest tests/test_transactions.py -v

# Run a single test
uv run pytest tests/test_users.py::TestLogin::test_valid_credentials_returns_tokens -v
```

---

## Full Stack with Docker Compose

```bash
# Build and start everything (web, worker, db, redis)
docker compose up --build

# Detached mode
docker compose up --build -d

# View logs
docker compose logs -f web
docker compose logs -f worker

# Stop all services
docker compose down

# Stop and wipe the database
docker compose down -v
```

---

## API Docs

```bash
# Swagger UI (requires server running)
open http://localhost:8000/api/schema/swagger-ui/

# Raw OpenAPI schema
open http://localhost:8000/api/schema/
```

---

## URL Structure

| Path | Description |
|---|---|
| `POST /auth/register/` | Register new user |
| `POST /auth/login/` | Login → returns JWT tokens |
| `POST /auth/refresh/` | Refresh access token |
| `POST /auth/logout/` | Logout (blacklist refresh token) |
| `GET/PATCH /auth/me/` | Current user profile |
| `GET/POST /accounts/` | Bank accounts CRUD |
| `GET/POST /credit-cards/` | Credit cards CRUD |
| `GET/POST /categories/` | Categories (system + custom) |
| `GET/POST /transactions/` | Transactions with filters |
| `PATCH /transactions/{id}/installments/{n}/pay/` | Mark installment as paid |
| `GET /reports/monthly/` | Monthly income vs expense summary |
| `GET /reports/annual/` | Annual totals by type |
| `GET /reports/by-category/` | Breakdown by category |
| `GET /reports/cash-flow/` | Daily cash flow |
| `GET /reports/credit-card-forecast/` | Upcoming installment forecast |
| `POST /reports/export/` | Async export (xlsx/pdf) → S3 |
| `GET /reports/export/{task_id}/` | Poll export task status |
| `POST /webhooks/stripe/` | Stripe subscription webhook |

---

## Project Structure

```
off/
├── manage.py
├── pyproject.toml
├── .env.example
├── docker-compose.yml
├── pytest.ini
├── off/                        ← Django project package
│   ├── settings/
│   │   ├── base.py
│   │   ├── development.py
│   │   └── test.py
│   ├── urls.py
│   └── celery.py
├── apps/
│   ├── users/                  ← Custom User model, JWT auth
│   ├── subscriptions/          ← Stripe plans, webhook, HasActiveSubscription
│   ├── accounts/               ← Account + CreditCard
│   ├── categories/             ← System defaults + custom categories
│   ├── transactions/           ← Transactions + installment algorithm
│   └── reports/                ← Analytics + async export
├── core/
│   └── permissions.py          ← HasActiveSubscription
└── tests/
    ├── conftest.py
    ├── factories/
    └── test_*.py               ← 106 tests
```

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `SECRET_KEY` | Django secret key | *(required)* |
| `DEBUG` | Debug mode | `True` |
| `DATABASE_URL` | PostgreSQL connection URL | `postgres://off_user:off_pass@localhost:5433/off` |
| `REDIS_URL` | Redis connection URL | `redis://localhost:6380/0` |
| `STRIPE_SECRET_KEY` | Stripe secret key | `sk_test_...` |
| `STRIPE_WEBHOOK_SECRET` | Stripe webhook signing secret | `whsec_...` |
| `AWS_ACCESS_KEY_ID` | AWS key for S3 exports | *(optional)* |
| `AWS_SECRET_ACCESS_KEY` | AWS secret for S3 exports | *(optional)* |
| `AWS_STORAGE_BUCKET_NAME` | S3 bucket for reports | `off-reports` |
| `AWS_S3_REGION_NAME` | S3 region | `us-east-1` |
