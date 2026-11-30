# Mini Shop — Order & Inventory Management

A full-stack e-commerce application demonstrating FastAPI, PostgreSQL, PL/pgSQL, and Next.js.

## Architecture

```
Next.js (Frontend) → Better Auth → Prisma → PostgreSQL (auth schema)
Next.js → Route Handler (JWT proxy) → FastAPI → PostgreSQL (app schema)
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15 (App Router), TypeScript, Tailwind CSS, shadcn/ui |
| Auth | Better Auth + Prisma (auth schema only) |
| Backend | FastAPI, Pydantic v2, SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 16, PL/pgSQL procedures & triggers |
| Migrations | Alembic (async) |
| Testing | pytest, testcontainers, locust |

## Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL 16+ (or Docker for testcontainers)
- Docker (for running tests)

## Setup

### 1. Database

```bash
# Create database
createdb minishop

# Apply schema
psql -d minishop -f database/schema.sql
```

Or use Alembic:
```bash
cd backend
alembic upgrade head
```

### 2. Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: .\venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your database URL and auth secret

# Run the server
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend

# Install dependencies
npm install

# Configure environment
cp .env.example .env.local
# Edit .env.local with your settings

# Run the dev server
npm run dev
```

### 4. Running Tests

Tests use testcontainers (requires Docker):

```bash
cd backend
pytest -v
```

Run specific test suites:
```bash
pytest tests/test_categories.py -v
pytest tests/test_orders.py -v
pytest tests/test_concurrency.py -v
```

## API Endpoints

### Public
| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/api/categories` | List categories |
| GET | `/api/categories/{id}` | Get category |
| GET | `/api/products` | List/search products |
| GET | `/api/products/{id}` | Get product details |

### Customer (authenticated)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/orders` | Place order (idempotent) |
| GET | `/api/orders` | List my orders |
| GET | `/api/orders/{id}` | Get order details |
| POST | `/api/orders/{id}/cancel` | Cancel pending order |

### Admin
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/categories` | Create category |
| PATCH | `/api/categories/{id}` | Update category |
| DELETE | `/api/categories/{id}` | Deactivate category |
| POST | `/api/products` | Create product |
| PATCH | `/api/products/{id}` | Update product |
| DELETE | `/api/products/{id}` | Deactivate product |
| GET | `/api/inventory/{product_id}` | View inventory |
| POST | `/api/inventory/{product_id}/restock` | Restock |
| POST | `/api/inventory/{product_id}/adjust` | Adjust stock |
| GET | `/api/inventory/{product_id}/movements` | Stock movements |
| POST | `/api/orders/{id}/confirm` | Confirm order |
| GET | `/api/admin/dashboard` | Dashboard stats |
| GET | `/api/admin/reports/sales` | Sales report |
| GET | `/api/admin/reports/inventory` | Inventory report |
| GET | `/api/admin/audit-logs` | Audit logs |

## Key Design Decisions

- **PL/pgSQL procedures** for order operations ensure transactional safety at the database level
- **Row locking in product_id order** prevents deadlocks during concurrent operations
- **Idempotent order creation** via unique idempotency keys
- **Append-only stock movement ledger** enforced by database trigger
- **Soft deletes** preserve referential integrity with historical orders
- **Audit logging** via database triggers with user context from application session variables

## Project Structure

```
mini-shop/
├── database/
│   └── schema.sql          # Full PostgreSQL schema
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI app
│   │   ├── config.py        # Settings
│   │   ├── database.py      # Async engine
│   │   ├── auth.py          # JWT auth
│   │   ├── utils.py         # Utilities
│   │   ├── models/          # SQLAlchemy models
│   │   ├── schemas/         # Pydantic schemas
│   │   ├── routers/         # API routers
│   │   └── migrations/      # Alembic migrations
│   ├── tests/               # pytest test suite
│   ├── requirements.txt
│   └── alembic.ini
├── frontend/                # Next.js app
└── PROJECT_CONTEXT.md
```
