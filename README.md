# expense_tracker

# Smart Expense Tracker API & Dashboard

A full-stack **Smart Expense Tracker** built with **Django**, **Django REST Framework**, **PostgreSQL**, **Celery/Redis**, and **Chart.js**. Designed with modular architecture, JWT authentication, database query optimization, rule-based auto-categorization, bulk CSV import/export, and asynchronous budget-limit alerts.

## Tech Stack
- **Backend:** Python, Django, Django REST Framework (DRF)
- **Authentication:** JWT (`djangorestframework-simplejwt`)
- **Database:** PostgreSQL (Docker) with indexing and `select_related` query optimization
- **Async Tasks:** Celery + Redis (Docker)
- **Frontend:** Bootstrap 5, Vanilla JavaScript, Chart.js (Bar & Pie visualizations)

## Features
- **JWT Auth & Custom User Model:** Register, login, token refresh, and monthly budget tracking per user.
- **CRUD & Analytics Endpoints:** Manage categories and expenses with `/api/expenses/analytics/monthly/` and `/api/expenses/analytics/category/` endpoints.
- **Rule-Based Auto-Categorizer (`expenses/services/categorizer.py`):** Automatically tags uncategorized expenses based on merchant/keyword rules (Food & Dining, Transport, Shopping, Bills & Utilities, Entertainment, Health, Education).
- **Bulk CSV Import & Export:** Upload `.csv` bank statements via `POST /api/expenses/upload-csv/` using `bulk_create()` and export data via `GET /api/expenses/export-csv/`.
- **Asynchronous Budget Alerts:** Triggers a Celery background task via `transaction.on_commit()` whenever an expense or CSV is added, sending an alert if monthly spending reaches >=80% or exceeds 100% of the user's budget.
- **Interactive Dashboard:** Responsive UI displaying budget summary cards, recent expenses, and live-updating Chart.js graphs.

## Local Setup

### 1. Start PostgreSQL & Redis (Docker)
```bash
docker run -d \
  --name expense_postgres \
  -e POSTGRES_DB=expense_tracker \
  -e POSTGRES_USER=expense_user \
  -e POSTGRES_PASSWORD=expense_pass \
  -v expense_pgdata:/var/lib/postgresql/data \
  -p 5433:5432 \
  postgres:16

docker run -d --name expense_redis -p 6379:6379 redis:alpine