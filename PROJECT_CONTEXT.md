# PROJECT_CONTEXT.md

## System Architecture

```
Next.js (App Router) → Better Auth → Prisma → PostgreSQL (auth schema)
Next.js → Route Handler (JWT proxy) → FastAPI → PostgreSQL (app schema)
```

- **Frontend**: Next.js with TypeScript, Tailwind, shadcn/ui (planned)
- **Auth**: Better Auth + Prisma owns the `auth` schema; issues JWTs
- **Backend**: FastAPI validates JWTs, owns all business logic in the `app` schema
- **Database**: PostgreSQL 15+ with two schemas: `auth` (Better Auth) and `app` (business)
- The frontend never talks to PostgreSQL directly

## Database Design Decisions

- **UUID primary keys** with `gen_random_uuid()` server defaults
- **Separate `app` schema** to isolate business data from auth
- **Inventory uses `quantity` + `reserved` columns** — available = quantity - reserved. CHECK constraint ensures reserved ≤ quantity
- **Stock movements are append-only** — enforced by a trigger that prevents UPDATE/DELETE
- **Deadlock prevention** — all PL/pgSQL procedures lock inventory rows in `product_id` order
- **Idempotent order creation** via unique `idempotency_key` on orders
- **Order lifecycle**: pending → confirmed → processing → shipped → delivered; pending/confirmed → cancelled
- **Audit logging** via trigger function; user context passed via `SET LOCAL app.current_user_id`
- **Soft deletes** for products and categories (`is_active` flag)

## Implemented Features

| Feature | Status |
|---|---|
| Database schema (SQL, all tables, indexes, constraints) | ✅ Implemented |
| PL/pgSQL: `place_order`, `confirm_order`, `cancel_order` | ✅ Implemented |
| PL/pgSQL triggers: `updated_at`, audit log, append-only stock | ✅ Implemented |
| SQLAlchemy models (all 7 tables) | ✅ Implemented |
| Pydantic schemas (all entities) | ✅ Implemented |
| FastAPI config, database, auth | ✅ Implemented |
| Categories API (CRUD, pagination, slug) | ✅ Implemented |
| Products API (CRUD, search, pagination, slug, auto-inventory) | ✅ Implemented |
| Orders API (place, confirm, cancel, list, detail via PL/pgSQL) | ✅ Implemented |
| Inventory API (get, restock, adjust, movements) | ✅ Implemented |
| Admin API (dashboard, sales report, inventory report, audit logs) | ✅ Implemented |
| JWT auth with role-based access (admin/customer) | ✅ Implemented |
| Alembic migration infrastructure | ✅ Implemented |
| Initial migration (applies full SQL schema) | ✅ Implemented |
| Test infrastructure (testcontainers, fixtures, JWT helpers) | ✅ Implemented |
| Category API tests | ✅ Implemented |
| Product API tests | ✅ Implemented |
| Order API tests (incl. idempotency, stock validation) | ✅ Implemented |
| Inventory API tests | ✅ Implemented |
| Concurrency tests (overselling prevention) | ✅ Implemented |
| Better Auth integration (frontend) | 🔲 Planned |
| Next.js frontend (customer + admin) | 🔲 Planned |
| Locust load tests | 🔲 Planned |
| README with setup instructions | 🔲 Planned |

## Current Project Status

**Backend is fully scaffolded.** All API routers, models, schemas, auth, database config, and tests are written. The SQL schema includes all tables, indexes, 3 PL/pgSQL procedures, and 3 trigger types. Tests have not been run yet (need Docker for testcontainers).

## Known Issues

- Tests not yet executed — need Docker running for testcontainers PostgreSQL
- `conftest.py` uses `ASIOTransport` from httpx which may need `httpx>=0.28` or adjustment
- Product list endpoint has overly complex count query logic that could be simplified
- No middleware actually sets `app.current_user_id` PostgreSQL variable for audit logging yet (middleware exists but is a no-op)

## Next Tasks

1. ~~Set up backend project structure~~ ✅
2. **Fix known issues** — simplify product list count, wire up audit user context middleware
3. **Run tests** — set up venv, install deps, run pytest with Docker
4. **Fix any test failures**
5. **Set up Next.js frontend** — scaffold, install deps, configure Better Auth
6. **Build frontend pages** — product listing, product detail, cart, orders, admin
7. **Add Locust load tests**
8. **Write README with setup instructions**

## Important Technical Decisions

- **PL/pgSQL for order operations** — `place_order`, `confirm_order`, `cancel_order` are database functions, not application-level logic. This ensures transactional safety regardless of which client calls them.
- **Row locking in product_id order** — prevents deadlocks when multiple transactions lock the same inventory rows.
- **JWT validation in FastAPI** — Better Auth issues tokens, FastAPI only validates. No session state in the API server.
- **Soft deletes** — products and categories are deactivated, not physically deleted, to preserve referential integrity with orders.
- **Alembic initial migration reads SQL file** — single source of truth for the schema; Alembic just applies it.
