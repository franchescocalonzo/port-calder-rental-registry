# DESIGN.md: Port Calder Rental Registry

Status: built and deployed. This file was committed before any application code, as the brief requires. Sections 1 to 11 are the plan as it was written then, and are kept as the record of that plan. What was decided or changed afterwards, including how deployment turned out, is in [section 12](#12-improvements-after-the-first-build).

This is the overview. For technical or specific detail, follow the links.

## 1. Document map

| Read this | For |
|---|---|
| [docs/BUSINESS.md](docs/BUSINESS.md) | The problem, users, goals, business rules, and what the seed data should show |
| [materials/README.md](materials/README.md) | The exam brief as received: required items, optional items, deliverables, logistics (the `.docx` copy is in the same folder) |
| [docs/BACKEND.md](docs/BACKEND.md) | Data model, business logic, import, API endpoints, backend tests |
| [docs/FRONTEND.md](docs/FRONTEND.md) | Routes, screens, behavior, accessibility, Vercel setup |
| [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md) | The build plan from start to finish: phases, steps, checks, commits, time budget |
| [docs/CODING_STYLE.md](docs/CODING_STYLE.md) | Code style and comment rules used for all code in this repo (also given to the AI tool as an instruction file) |

## 2. Summary

Port Calder's Rental Housing Office charges every rental unit an annual registration fee and tracks it in spreadsheets today. We are building a small internal tool for office staff to:

1. See each property's total outstanding balance.
2. See every unit's fees with amount paid, balance and a clear status (paid, partly paid, unpaid, overdue).
3. Record payments, with the server rejecting bad input and balances updating right away.
4. Load registry data from a JSON file in the seed format, at startup or by manual upload, all-or-nothing.
5. Sign in as a staff user. Every payment records who entered it.
6. Search properties by address, filter units by status, and see each fee's payment history.
7. Add a property and its units from the UI. New units get the annual fees still ahead, not the ones already due.

Details: [docs/BUSINESS.md](docs/BUSINESS.md).

## 3. Tech stack

| Layer | Choice |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS (shadcn-style design), Zod, React Router, native `fetch` |
| Backend | Python, Django, Django REST Framework, Django ORM |
| Database | PostgreSQL |
| Infra | Docker, Docker Compose v2, GitHub Actions |
| Auth | DRF token auth (`rest_framework.authtoken`, built in), Django `User` |
| Hosting target | Frontend on Vercel, Django on Render (Docker) with managed PostgreSQL |

Dependency policy: keep it small. Sign-in uses DRF's built-in token auth, so it adds no package. Approved: `django-cors-headers` (CORS), `gunicorn` (production server) and `zod` (frontend validation schemas). No component library, state-management library, HTTP client library or ORM add-ons. Full lists: [BACKEND.md](docs/BACKEND.md) and [FRONTEND.md](docs/FRONTEND.md).

## 4. Architecture

Frontend and backend are separate apps in one repository (monorepo). They talk over a JSON API.

```
React SPA (Vite) ──fetch──> Django REST API ──ORM──> PostgreSQL
                              │
                              └── services/  (all business logic)
```

Principles:

- **Business logic lives in Django service modules**, separate from API views and serializers.
- **All money is `DecimalField`.** Never float. The seed data has a case that breaks with float ([BUSINESS.md](docs/BUSINESS.md)).
- **The payments table is the ledger.** A `FeeBalance` table keeps each fee's running total, updated in the same transaction as the payment, so screens never sum the ledger. Status is derived, not stored.
- **One import service** serves both the startup seed and the manual upload, in one `transaction.atomic()`.
- **The server is the authority on validation.** A Zod schema on the client gives instant format checks, and the server re-checks everything. Its field errors show next to the field.
- **Everything except login needs a token.** The server sets `created_by` on each payment from the signed-in user.

### Data model

Five tables of our own (PostgreSQL), plus Django's `auth_user` and `authtoken_token` for sign-in. Full detail and sample queries: [docs/BACKEND.md](docs/BACKEND.md) section 3.

| Model (table) | Main fields | Rules |
|---|---|---|
| `Property` (`properties`) | `code` (P1, P2...), `address` | Both unique. |
| `Unit` (`units`) | `property`, `label` (1A, 101...) | One label per property. |
| `Fee` (`fees`) | `unit`, `year`, `amount`, `due_date` | One fee per unit per year. Amount above zero. Money is `Decimal`, never float. |
| `FeeBalance` (`fee_balances`) | `fee` (one to one), `amount_paid`, `updated_at` | The running total of a fee, updated with each payment in the same transaction. Never negative. |
| `Payment` (`payments`) | `fee`, `amount`, `received_on`, `method` (check, cash, card), `reference` (optional), `created_at`, `created_by` | The ledger. Never edited or deleted. Amount above zero. `created_by` is set by the server from the signed-in user. |

A fee's status (paid, partly paid, unpaid, overdue) is worked out when it is read, never stored.

### API endpoints

All under `/api/`, JSON, and a token is required except for health and login. Full request and response detail: [docs/BACKEND.md](docs/BACKEND.md) section 5.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health/` | Is the app and its database up. Public. |
| POST | `/auth/login/` | Username and password in, token out. |
| POST | `/auth/logout/` | Ends the token. |
| GET | `/auth/me/` | Who is signed in. |
| GET | `/properties/` | Properties with unit count, balances and status. `?search=` filters by address. |
| POST | `/properties/` | Adds a property with its units and fees. |
| GET | `/properties/{id}/` | One property: units, fees, statuses and payment history. |
| POST | `/properties/{id}/units/` | Adds a unit, with its fees, to a property. |
| GET | `/fee-schedule/` | The default fees for a new unit. Pre-fills the add forms. |
| POST | `/fees/{id}/payments/` | Records a payment. The server checks it and answers with field errors if it is wrong. |
| POST | `/import/` | Uploads a registry JSON file in the seed format. All or nothing. |

### Screens

Six screens and three dialogs. A rough sketch of the main two, and the detail of each: [docs/FRONTEND.md](docs/FRONTEND.md) section 4.

| Route | Screen |
|---|---|
| `/login` | Sign in. The only public page. |
| `/` | Properties list: address, unit count, outstanding balance, overdue amount. Search by address. **Add property** opens a dialog. |
| `/properties/:id` | Property: one panel per unit with its status, year coverage and balance. A panel opens to the annual fee breakdown (**Record payment** under any fee that owes) and the payment history. **Add unit** opens a dialog. A status filter narrows the units. |
| `/import` | Upload a registry file, with a short guide to what is accepted. |
| `*` | Page not found. |

```
Properties                         Property: 120 Oak Street              [Overdue $936.00]
+-------------------------------+  +----------------------------------------------------+
| Search property address...    |  | Units (+)         [ All statuses v ]      4 units  |
| [+ Add property]              |  | +------------------------------------------------+ |
|                               |  | | Unit 2A                           [ Overdue ]  | |
| 120 Oak Street      $936.00   |  | | Year coverage: 2026-2027                       | |
|   4 units           Overdue   |  | | Total outstanding  $512.00                     | |
| 48 Harbor View Rd   $780.00   |  | +------------------------------------------------+ |
| 7 Calder Mill Lane  $1,036.00 |  |   Year  Due date  Fee  Paid  Balance  Status       |
+-------------------------------+  |   2026  Jul 1    $250  $0    $250    Overdue       |
                                   |         [Record payment +]                         |
                                   |   [View payment history v]                         |
                                   +----------------------------------------------------+
```

## 5. Repository layout

```
port-calder-rental-registry/
├── backend/                 # Django project (see docs/BACKEND.md)
├── frontend/                # Vite React app (see docs/FRONTEND.md)
├── seed/registry.json       # Provided seed data (unchanged)
├── materials/               # The exam brief as received (project-brief.docx and the original README), unchanged
├── docs/                    # BUSINESS, BACKEND, FRONTEND, CODING_STYLE, IMPLEMENTATION
├── docker-compose.yml
├── render.yaml              # Render Blueprint for the backend
├── .env.example
├── .github/workflows/ci.yml
├── DESIGN.md                # This file
├── AI_NOTES.md              # Updated as the work goes on
└── README.md                # How to run, status, what was cut (replaces the brief; written at the end)
```

## 6. Configuration and environments

All configuration comes from environment variables. `.env.example` is committed. Real `.env` files are not.

| Variable | Used by | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | backend | Django secret |
| `DJANGO_DEBUG` | backend | `true` locally, `false` in production |
| `DJANGO_ALLOWED_HOSTS` | backend | Comma-separated host list |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | backend, compose | Database credentials |
| `CORS_ALLOWED_ORIGINS` | backend | Comma-separated frontend origins |
| `REGISTRY_TODAY` | backend | Optional fixed date for tests and demos. The app refuses to start with it set in production. |
| `DEMO_STAFF_PASSWORD` | backend, compose | Password for the seeded demo users `user1` and `user2` |
| `SEED_FILE_PATH` | backend | Where the seed command reads the registry file (default `seed/registry.json`) |
| `REGISTRY_TIME_ZONE` | backend | The office's IANA time zone (default `America/New_York`, assumed until confirmed). Decides when a fee becomes overdue. |
| `POSTGRES_SSLMODE` | backend | `require` for a hosted database, unset locally |
| `FRONTEND_HOST_PORT`, `BACKEND_HOST_PORT` | compose | Where the app (default `54173`) and the API (default `54800`) appear on the reviewer's computer. Unusual on purpose, so they never clash with anything already running. |
| `POSTGRES_HOST_PORT` | compose | The port a database client uses on the reviewer's computer. Default `54329` on `127.0.0.1`, so it never clashes with a Postgres already running on `5432`. |
| `PORT` | backend | Set by the host. The server binds to it (default 8000). |
| `WEB_CONCURRENCY`, `WEB_THREADS` | backend | Optional. Gunicorn worker processes (default 2) and threads per worker (default 8). Hosts such as Render may set `WEB_CONCURRENCY` themselves. |
| `LOG_LEVEL` | backend | Minimum log level (default `INFO`) |
| `VITE_API_URL` | frontend | Backend base URL (build-time) |

CORS: local development allows `http://localhost:54173`. Production allows only the Vercel frontend origin. No wildcard.

## 7. Docker and CI

### Docker Compose v2 (works on Apple Silicon and x86 Linux)

| Service | Notes |
|---|---|
| `db` | Official `postgres` image (multi-arch), named volume, `pg_isready` healthcheck |
| `backend` | Built from `backend/Dockerfile` with the repository root as the build context (python slim, multi-arch; the seed file is copied into the image). Startup order: safety checks first (stops on a bad configuration), wait for `db`, `migrate`, `seed_registry`, `seed_demo_users`, then the server on `$PORT` (default 8000). Details in [BACKEND.md](docs/BACKEND.md) 6.1. |
| `frontend` | Built from `frontend/Dockerfile`. Runs the Vite dev server (port 5173 inside the container, 54173 on your computer) with `VITE_API_URL` pointing at the backend (54800 on your computer). |

`docker compose up` is the only command needed. The compose file doesn't depend on any hosting provider.

### GitHub Actions (`.github/workflows/ci.yml`), on every push

1. **Backend:** PostgreSQL service container, install requirements, run `python manage.py test`.
2. **Frontend:** install, type-check and build (`tsc` and `vite build`).

## 8. Deployment target

- **Frontend (Vercel):** project root `frontend/`, `VITE_API_URL` set in the dashboard, `vercel.json` rewrites for React Router.
- **Backend (Render):** runs `backend/Dockerfile` as a Docker web service, described by a `render.yaml` Blueprint at the repo root. It uses the same environment variables and the same `entrypoint.sh` as Docker Compose, so local and hosted behave the same. Health check path: `/api/health/`. Served with `gunicorn` on `$PORT`.
- **Database:** a managed Postgres that does not expire after 30 days (Neon's free tier, to be confirmed at deploy time), in the same region as the backend, with `POSTGRES_SSLMODE=require`. Render's free Postgres expires after 30 days and has no backups, which is risky because the review call may come later.
- **Free tier caveat:** a free Render web service sleeps after 15 minutes idle and takes about a minute to wake. The README tells reviewers this and gives the URL.
- **Deploy runbook** (each side needs the other's URL, so the order matters):
  1. Create the Postgres database and note its connection values.
  2. Create the Render service from the Blueprint. Set the secrets in the dashboard: `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DEMO_STAFF_PASSWORD`, the `POSTGRES_*` values. Use a temporary `CORS_ALLOWED_ORIGINS`. Deploy and check `/api/health/`.
  3. Create the Vercel project (root `frontend/`) with `VITE_API_URL` set to the Render URL. Deploy.
  4. Set `CORS_ALLOWED_ORIGINS` on Render to the Vercel production URL and redeploy.
  5. Smoke test: health check, sign in as a demo user, open the properties list, record a payment.
  Vercel preview URLs are not in the CORS list, so only the production URL works against the backend.
- **Demo credentials:** the deployed instance uses its own `DEMO_STAFF_PASSWORD`, shared privately with the reviewers, not the local default.
- Deployment is an optional item in the brief that we plan to do. The design avoids provider lock-in.

## 9. Decisions on things the brief left open

| Open point | Decision | Why |
|---|---|---|
| What "today" is for status | Real current date, overridable with `REGISTRY_TODAY` | Correct in production, deterministic in tests |
| Overdue vs partly paid | Overdue wins when past due and not fully paid | Matches the brief's definition of overdue |
| What counts as outstanding | All fee balances, plus a separate `overdue_balance` | Staff see total owed and what is late |
| Overpayment | Rejected with a field error on `amount` | Balances never go negative; simple |
| Payment in the future | Rejected | A payment is recorded when received |
| Prepayment of a future-year fee | Allowed (the seed has examples) | The seed data requires it |
| Editing or deleting payments | Not supported. Corrections would be a reversing entry later. | Honest audit trail and less code |
| Authentication | DRF token sign-in. Every endpoint except login requires a token. No roles. | Mimics a real internal tool with the least code and no new package. Tokens suit a Vercel frontend with a separate backend. |
| Demo users | `user1` and `user2`, created by `seed_demo_users`. Password from `DEMO_STAFF_PASSWORD`. | Lets us show different users using the same endpoints, without hardcoded production credentials |
| Token storage | Browser `localStorage` | Simple. Known XSS exposure; production would use short-lived tokens or httpOnly cookies |
| Who entered a payment | `created_by` (user id) and `created_at`, set by the server. Null for startup-seed payments. | Optional item in the brief ("record who entered each payment"); the id is enough to show who entered it |
| Payment history | Included in the property detail response | One request instead of one per fee |
| Search and filter | Address search on the server (`?search=`). Status filter in the browser. | Status is computed, so filtering it on the server adds complexity for little value |
| Backend host | Render (Docker) with managed PostgreSQL | Runs our Docker image unchanged |
| UI components | Plain Tailwind styled like shadcn (shared design tokens, small components). Native `<dialog>` and `<select>`. No component library. | The shadcn look with no extra packages. Native elements give focus and keyboard behavior for free. |
| Responsive | Mobile first. Properties are rows and fees are cards, so one layout works from phone to desktop. | Staff may use phones; the same data and text statuses on every screen size |
| Client validation | Zod schemas, one file per form. Format rules only. The server stays the authority. | Rules are easy to find and change in one place, and the UI can't bypass the server |
| API responses | One shape everywhere. Success returns the object (lists as `{ count, results }`). Every error is `{ error: { code, message, request_id, fields? } }`, built by one handler. | The frontend handles errors one way, and it stays compatible when pagination is added |
| Dates and time zone | `DateField` for due and received dates, UTC timestamps for `created_at`, one `current_date()` in the office's time zone (`REGISTRY_TIME_ZONE`, default `America/New_York`, easy to change) | Overdue flips at the office's local midnight, never by server or browser accident |
| Balances | A `FeeBalance` table (one row per fee), updated by the payment service in the same transaction. Not a database trigger. `rebuild_balances` repairs any drift. | Screens never sum the ledger, so they stay fast, and the code stays easy to read and test. A trigger needs raw SQL and is harder to test. |
| Query strategy | List totals in one SQL query over the fee and balance tables. Detail uses `select_related` and a prefetch for history. A query-count test guards it. | Constant number of queries however much data there is |
| Startup safety | Checks run first and stop the deploy on unsafe settings. `DEBUG` defaults to off. | A bad configuration fails early with a clear message |
| Health check | `GET /api/health/`, public, checks the database | Lets the host know the service is up |
| Logging | One `key=value` line per event with fixed base fields (`time`, `level`, `process`, `event`, `request_id`, `user`), written through one helper. Python's built-in `logging`, stdout. | Readable by support and developers, greppable by `request_id`, and no package |
| Login rate limit | DRF scoped throttle, 10 per minute | Login is public and tokens don't expire |
| Database host | A non-expiring managed Postgres (Neon free tier), not Render's free Postgres | Render's free database expires after 30 days |
| Import atomicity | One `transaction.atomic()`; any error saves nothing | Staff never end up with half a file loaded |
| Import idempotency | Exact duplicate payments (same fee, amount, date, method, reference) are skipped | Payments have no natural key; makes re-upload safe |
| Import vs existing data | Never overwrites. A fee with a different amount or due date is an error. | Prevents silent changes to charged fees |
| Manual upload | Same file format and same service as the startup seed | One set of rules, less code |
| Adding properties and units | Staff enter only an address and unit labels (`POST /api/properties/`, `POST /api/properties/{id}/units/`). The property code (P1, P2...) is generated. | Matches the design mockups, and keeps the code scheme out of the form |
| Fees for new units | A new unit gets, for each fee year in the registry, that year's usual amount and due date (the most common pair), but only when that due date is today or later. Fees already due are not charged. An empty registry gives no fees. | A new property must not start with an overdue balance for a year that was over before it existed. Deriving the schedule from existing data needs no extra setting. |
| Table names | Standard SQL names: `properties`, `units`, `fees`, `fee_balances`, `payments` (set with `db_table`, applied by a migration that only renames). Django's own tables keep their names. | Easy to read and query. The exact names and sample queries are in docs/BACKEND.md section 3.1. |
| Unit and property status | Only the four statuses from the brief: paid, partly paid, unpaid, overdue. The server works out a unit's (and a property's) status from its fees: overdue if any is overdue, paid if nothing is owed, partly paid if something is paid and something is owed, unpaid if nothing is paid. No fees: no status. | One vocabulary everywhere (fees, units, properties, filter). "Outstanding" only names the amount owed. The frontend never adds up money. |
| Theme and layout | Light theme for now, following the design mockups: property rows, one panel per unit (one open at a time) with a fee breakdown and an inline payment history, and modals for payment, add property and add unit | The mockups are the reference. Colors are tokens, so a dark theme is a later change. |
| Currency display | Two-decimal numbers with a `$` prefix in the UI | The brief doesn't name a currency |

## 10. What we plan to cut

Not built:

- Generating next year's fees
- Frontend test of the payment form
- Roles and permissions, pagination, audit log, editing or reversing payments

Optional items we plan to build, after the required items are done: payment history, deploy (Vercel and Render), search and filter, sign-in, who entered each payment, and adding a property and its units from the UI. If time runs short, cut in this order: deploy first, then the status filter, then payment history. Sign-in and `created_by` stay, since every endpoint depends on them.

The full required and optional list is in the brief: [materials/README.md](materials/README.md).

## 11. Production plan for a real city (short)

- **Auth and roles:** move from demo users to the city's SSO (or managed Django accounts), with read-only and record-payment roles. Use short-lived tokens or httpOnly cookies instead of `localStorage`, move the login rate limit to a shared cache, and remove the demo users. `created_by` is already recorded on every payment.
- **Audit:** payments stay append-only. Corrections are reversing entries with a reason. Keep a change log for fees.
- **Data scale:** pagination and indexes on `Fee.unit`, `Payment.fee`, `Fee.due_date`. Balances already come from the balance table. Add a database trigger or constraint if anything other than the app ever writes payments. Add `Idempotency-Key` support on payment creation so a retried request can't record a payment twice.
- **Operations:** managed PostgreSQL with backups and point-in-time recovery, HTTPS everywhere, secrets in the host's secret manager, `gunicorn` behind a proxy, structured logs and error tracking.
- **Release:** CI runs tests and a build, then deploys. Migrations run as a release step.
- **Fee generation:** a yearly job (or admin action) creates next year's fees per unit, idempotently.
- **Data entry:** bulk import for the existing spreadsheets, with a dry-run report before committing.
- **Compliance:** retention policy for payment records, and privacy review for owner contact data if it is added later.

## 12. Improvements after the first build

Changes made after the first version of the code was generated, from using it. The sections above describe the first build.

| Change | Decision |
|---|---|
| **Fees configured when adding a property or unit** | Staff can set the year, amount and due date of the fees. Left alone, the default still charges only the fees still ahead. A past due date is allowed when typed on purpose (late registration): that fee starts Overdue and counts in the outstanding and overdue balances. The form warns before saving. See `docs/BACKEND.md` 9.1 and `docs/FRONTEND.md` 9.1. |
| **Deployment (how the plan turned out)** | Deployed as planned: the backend on Render (Docker, from `render.yaml`), the database on Neon (free tier, which does not expire after 30 days, using the direct host and `POSTGRES_SSLMODE=require`), and the frontend on Vercel. Section 8 above says "to be confirmed" for the database. Neon is the confirmed choice. |
| **Local ports** | Docker Compose publishes the app on `54173`, the API on `54800` and the database on `127.0.0.1:54329`, so they never clash with services the reviewer already runs. The database port lets any database client connect. All three can be changed in `.env`. |
| **Threaded server workers** | Gunicorn uses threaded workers. With the default plain workers, a browser's spare idle connections could block every request until a worker timed out (see `docs/BACKEND.md` 9.2). |
