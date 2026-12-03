# Port Calder Rental Registry

## 1. Application Overview

An internal tool for the Port Calder Rental Housing Office. Every rental unit is charged an annual registration fee. Staff use this app to:

- see what each property and unit owes,
- see the status of every fee (**Paid**, **Partly paid**, **Unpaid**, **Overdue**),
- record payments, with the server refusing bad input and showing the message beside the right field,
- see who entered each payment.

**Stack:** React + TypeScript + Vite + Tailwind, Django + Django REST Framework, PostgreSQL, Docker Compose, GitHub Actions. Hosted on Vercel (frontend), Render (backend) and Neon (database).

## 2. Scope: What to Expect

| Feature | What to Expect |
|---|---|
| Sign in | Username and password. Wrong details show an error. Too many tries are slowed down. |
| Properties list | Each address with its unit count, outstanding balance and status. Search by address. |
| Property details | One panel per unit with a status, the years it covers and its total outstanding balance. Filter units by status. |
| Annual fee breakdown | Per year: due date, fee, paid, balance and status. |
| Record payment | Amount, date received, method (check, cash or card) and an optional reference. The server rejects bad input and the balance updates right away. |
| Payment history | Every payment of a unit with its date, year, method, reference and who recorded it. |
| Add property / Add unit | Enter the units and the annual fees (year, amount, due date). A property's fees go to every unit in it. |
| Import | Upload a JSON file in the seed format to add test data. All or nothing. The page has a short guide. |
| Page not found | Any unknown address shows a page with a link back. |

## 3. Optional Requirements

- [ ] Frontend test of the payment form
- [x] Payment history for each unit on the property screen
- [x] Deployed to a free hosting tier
- [x] Filter units by status and search properties by address
- [x] Staff sign-in
- [x] Record who entered each payment and when
- [x] Add a property and its units from the UI
- [ ] Generate next year's fees for every unit

Also added beyond the brief: a registry file upload page, and editable annual fees when adding a property or unit.

## 4. Production Testing

- **App:** https://port-calder-registry-by-francesco.vercel.app
- **API health:** https://port-calder-registry-api.onrender.com/api/health/

The backend runs on a free plan and sleeps when idle. **The first request can take about a minute.**

| Username | Password |
|---|---|
| user1 | Calder-Demo-2026 |
| user2 | Calder-Demo-2026 |

**Quick test**

1. Open the app and sign in.
2. The list starts with the 3 seed properties: 120 Oak Street, 48 Harbor View Road and 7 Calder Mill Lane. Balances change as people test, and other properties may appear.
3. Open a property that shows **Overdue**, then open a unit with an **Overdue** fee.
4. Click **Record payment**, then **Full amount**, then save. The fee turns **Paid** and the balance drops.
5. Try to pay more than the balance, or enter `0`. The message shows beside the field.
6. Click **View payment history**. Your payment shows "Recorded by user1".

## 5. User Guide

| To do this | Do this | You will see |
|---|---|---|
| Sign in | Enter a username and password, then **Sign in**. | The properties list. |
| Sign out | Click **Sign out** in the sidebar (on a phone, open the menu first). | The sign-in page. |
| Browse properties | Use the list. Type in **Search property address**. | Rows with address, units, outstanding balance and status. "Overdue $X" shows when something is past due. |
| Open a property | Click a row. | Its units, each with a status and total outstanding. |
| Filter units | Pick a status in the dropdown above the units. | Only units with that status. |
| Inspect fees | Click a unit to open it. | **Annual fee breakdown**: year, due date, fee, paid, balance and status. Only one unit is open at a time. |
| Understand statuses | See below. | |
| Record a payment | Under a fee with a balance, click **Record payment**. Fill the form and save. | The balance and status update. A message says it was saved. |
| View payment history | In an open unit, click **View payment history**. | Date, year, method, reference, amount and who recorded it. |
| Add a unit | Click the **+** beside **Units**. Enter a label and the fees. | The new unit opens with its fees as Unpaid. |
| Add a property | On the list, click **Add property**. Enter the address, units and fees. | The new property opens. Every unit has the fees you entered. |
| Import test data | Open **Import**, pick a `.json` file, click **Upload**. | Counts on success, or every problem with its location. Nothing is saved on failure. |

**Statuses**

| Status | Meaning |
|---|---|
| Paid | The fee is fully paid. |
| Partly paid | Something is paid, but not all, and it isn't past due. |
| Unpaid | Nothing is paid, and it isn't past due. |
| Overdue | The due date has passed and the fee isn't fully paid. A fee due today isn't overdue until tomorrow. |

A unit or property shows its worst status. Money is shown in dollars.

**Fees on new units:** the form starts with the usual fees that are still ahead. You can edit, add or remove rows. If you enter a due date that has already passed, the form warns you, and that fee starts as **Overdue**.

## 6. Quick API Endpoints Reference

All endpoints are under `/api/` and need the header `Authorization: Token <token>`, except health and login.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health/` | Checks that the app and database are up. No token needed. |
| POST | `/api/auth/login/` | Exchanges a username and password for a token. |
| POST | `/api/auth/logout/` | Ends the token. |
| GET | `/api/auth/me/` | Returns the signed-in user. |
| GET | `/api/properties/` | The properties list with unit count, balances and status. Optional `?search=` filters by address. |
| POST | `/api/properties/` | Adds a property with its units and fees. |
| GET | `/api/properties/{id}/` | One property with its units, fees, statuses and payment history. |
| POST | `/api/properties/{id}/units/` | Adds a unit, with its fees, to a property. |
| GET | `/api/fee-schedule/` | The default fees a new unit gets, used to pre-fill the add forms. |
| POST | `/api/fees/{id}/payments/` | Records a payment on a fee. Returns the payment and the fee's new balance. |
| POST | `/api/import/` | Uploads a registry JSON file (multipart, field `file`, up to 1 MB). |

Errors always look the same: `{ "error": { "code", "message", "request_id", "fields" } }`. Money is a string with two decimals, such as `"250.00"`.

## 7. Local Testing

**You need** Docker with Compose v2. Nothing else.

```
docker compose up
```

The first run builds the images and takes a few minutes. It starts the database, applies the migrations, loads the seed data, creates the demo users, then starts the API and the UI.

| What | Where |
|---|---|
| App | http://localhost:54173 |
| API | http://localhost:54800/api/ |
| Health check | http://localhost:54800/api/health/ |

The ports (app 54173, API 54800, database 54329) are unusual on purpose, so they never clash with anything you already run. To change them, copy `.env.example` to `.env` and edit them there.

**Local demo accounts:** `user1` and `user2`, password `1234`.

**Database**

| Setting | Value |
|---|---|
| Host | `localhost` |
| Port | `54329` |
| Database | `registry` |
| User | `registry` |
| Password | `registry` |

Connect with any client (TablePlus, DBeaver, DataGrip, `psql`). The port is open only on your own computer. It is `54329`, not `5432`, so it never clashes with a Postgres you already run. Change it with `POSTGRES_HOST_PORT` in `.env`.

Or open a SQL prompt without any client:

```
docker compose exec db psql -U registry -d registry
```

Tables: `properties`, `units`, `fees`, `fee_balances`, `payments`, plus Django's `auth_user`. The user who recorded a payment is `payments.created_by_id`. Sample queries are in [docs/BACKEND.md](docs/BACKEND.md) section 3.1.

**Useful commands**

| Command | What it does |
|---|---|
| `docker compose logs -f backend` | Follows the backend logs. |
| `docker compose ps` | Shows what is running. |
| `docker compose stop` | Stops everything and keeps the data. |
| `docker compose up -d` | Starts it again in the background. |
| `docker compose restart backend` | Restarts only the backend. |
| `docker compose down -v` | Removes everything including the data. The next `up` starts clean and reloads the seed. |

To change any setting, copy `.env.example` to `.env`.

## 8. Application Logs and Monitoring

Logs are one line each, written as `key=value`:

```
time=2026-12-03T03:39:22Z level=INFO process=request event=completed request_id=req_519e05fd54b8 user=user1 method=GET path=/api/properties/ status=200 duration_ms=55
```

Every line has `process`, `event`, `request_id` and `user`. All lines from one request share the same `request_id`, which is also sent back as the `X-Request-ID` response header.

| Action | Log Lines | Who and What |
|---|---|---|
| Sign in | `auth login_succeeded`, `auth login_failed`, `auth throttled` | A failed attempt logs the username that was tried and the reason. |
| Sign out | `auth logout` | Logs the user who signed out. |
| Record payment | `payment recorded`, `payment rejected` | Logs the user, fee ID, amount, method, and new balance. A rejection logs which fields failed. |
| Add property | `registry property_added` | Logs the user, property ID and code, number of units, and fees. |
| Add unit | `registry unit_added` | Logs the user, property ID, unit ID, and number of fees. |
| Import | `import started`, `import finished`, `import failed` | Logs the user, source, import counts, or number of problems. |
| Every request | `request completed` | Logs the user, HTTP method, path, status code, and request duration. |

Passwords, tokens and request bodies are never logged.

**On Render:** open the dashboard, choose the `port-calder-registry-api` service, then **Logs**. Search for `user=user1` to follow one person, `process=payment` to see payments, or a `request_id` to follow one request. **Locally:** `docker compose logs -f backend`.

## 9. Running Tests

```
docker compose run --rm --entrypoint "python manage.py" backend test registry
```

This runs **131 backend tests** against PostgreSQL. They cover:

- balance and status math, including the split payments that need exact decimals,
- the payment rules (amount, overpayment, date, method, reference),
- adding properties and units, with default and configured fees,
- the API: response shapes, sign-in, tokens and the login throttle,
- the import: all-or-nothing, repeat uploads, conflicts,
- startup safety checks and logging.

There are no frontend tests. GitHub Actions runs the backend tests on every push, plus a production-settings check, the frontend type check and build, and the backend image build. To run the frontend checks locally: `docker compose exec frontend npm run typecheck`.

## 10. Project Structure

| Path | What is in it |
|---|---|
| `backend/registry/` | The Django app: models, views, serializers, URLs, startup checks, logging. |
| `backend/registry/services/` | The business logic: balances, payments, registration, import. |
| `backend/registry/tests/` | The backend tests. |
| `backend/config/` | Django settings. |
| `frontend/src/pages/` | The screens. |
| `frontend/src/components/` | Dialogs, cards and the UI building blocks. |
| `frontend/src/api/` | The API client. |
| `seed/registry.json` | The data loaded on first start. |
| `docs/` | Detailed docs: business rules, backend, frontend. |
| `docker-compose.yml`, `render.yaml` | Local start and the Render deploy. |
| `.github/workflows/ci.yml` | The CI workflow. |

More: [DESIGN.md](DESIGN.md) (decisions and the production plan), [docs/BUSINESS.md](docs/BUSINESS.md), [docs/BACKEND.md](docs/BACKEND.md), [docs/FRONTEND.md](docs/FRONTEND.md), [AI_NOTES.md](AI_NOTES.md).

## What I would do next

1. Add idempotency keys to payment creation, so a retried request can never record a payment twice.
2. Add roles, token expiry and a shared login rate limit before real use.
3. Move the property totals into SQL aggregates, with pagination, once the data grows.
4. Check the office's real time zone. It decides when a fee becomes overdue, and the default is `America/New_York`.

## Time spent

_To be filled in by the author._
