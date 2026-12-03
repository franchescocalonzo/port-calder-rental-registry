# Port Calder Rental Registry

An internal tool for the Port Calder Rental Housing Office. Staff see each property's outstanding balance, see every unit's fees with a clear status (paid, partly paid, unpaid, overdue), and record payments. The server checks every payment and refuses bad input with a message beside the right field.

Stack: React + TypeScript + Vite + Tailwind (frontend), Django + Django REST Framework (backend), PostgreSQL, Docker Compose, GitHub Actions.

## Run it

You need Docker with Compose v2. Nothing else.

```
docker compose up
```

This starts the database, applies the migrations, loads the seed data, creates two demo users, and starts the API and the UI. The first run builds the images, so it takes a few minutes.

| What | Where |
|---|---|
| The app | http://localhost:5173 |
| The API | http://localhost:8000/api/ |
| Health check | http://localhost:8000/api/health/ |

**Sign in with** `user1` or `user2`, password `1234`. Two users exist so you can see the history show who entered each payment.

To start from scratch (new database, seed loaded again): `docker compose down -v`, then `docker compose up`.

All settings have working defaults. To change any, copy `.env.example` to `.env`.

## Look at the database

With the app running, open a SQL prompt:

```
docker compose exec db psql -U registry -d registry
```

The tables are `properties`, `units`, `fees`, `fee_balances` and `payments` (plus Django's `auth_user` for the users). The user who recorded a payment is `payments.created_by_id`, joined to `auth_user.username`. Sample queries are in [docs/BACKEND.md](docs/BACKEND.md) section 3.1.

## Run the tests

```
docker compose run --rm --entrypoint "python manage.py" backend test registry
```

This runs 114 backend tests against PostgreSQL. GitHub Actions runs the same tests, a production-settings check, the frontend type check and build, and the backend image build on every push.

## What is done

Everything in the brief's required list, plus these optional items:

- Payment history for each fee, showing who entered each payment
- Search properties by address, filter units by status
- Staff sign-in (token based) with demo users
- Record who entered each payment (the user id and the time)
- A page to upload a registry file in the same format as the seed
- Add a property and its units from the UI, and add a unit to a property. New units get the annual fees still ahead (the usual amount and due date of each fee year, only for years not yet due), so a new property never starts with an overdue balance.

The screens follow the design mockups (light theme): property rows, one panel per unit that expands to its year coverage, annual fee breakdown and payment history (one open at a time), and modals for recording a payment, adding a property and adding a unit.

Also done: a page-not-found screen, a layout that works from phone to desktop, and accessibility basics (labelled fields, keyboard use, status always in words, form errors announced to screen readers).

## What was cut

- Generate next year's fees
- A frontend test of the payment form
- Roles and permissions, pagination, editing or reversing a payment (see the production plan in `DESIGN.md`)

## What is not done yet

- **Deployment.** The files are ready (`render.yaml` for the backend, `frontend/vercel.json` for the frontend), and the steps are in `DESIGN.md` section 8. It needs the hosting accounts, so it has not been done.
- **A screen reader check.** The keyboard flow, labels, announcements and phone layout were checked by driving the real UI in a browser, but nobody has listened to it with a screen reader yet.
- **Two staff paying the same fee at the same instant** is protected by a database row lock, but there is no automated test for it.

## What I would do next

1. Deploy it (Render for the API, Vercel for the UI), then run the smoke test in `DESIGN.md`.
2. Check the office's real time zone. It decides when a fee becomes overdue, and the default is `America/New_York`.
3. Add idempotency keys to payment creation, so a retried request can never record a payment twice.
4. Add roles, token expiry and a shared login rate limit before real use.
5. Move the property totals into SQL aggregates with pagination once the data grows.

## Time spent

_To be filled in by the author._

## Where to read more

| File | What it covers |
|---|---|
| [DESIGN.md](DESIGN.md) | The overview: stack, decisions, deployment, what was cut, the production plan |
| [docs/BUSINESS.md](docs/BUSINESS.md) | The problem, the business rules, and what the seed data should show |
| [docs/BACKEND.md](docs/BACKEND.md) | Data model, business logic, API, logging, tests |
| [docs/FRONTEND.md](docs/FRONTEND.md) | Screens, behavior, accessibility |
| [docs/CODING_STYLE.md](docs/CODING_STYLE.md) | The code style used |
| [AI_NOTES.md](AI_NOTES.md) | How AI was used |
| [materials/](materials) | The exam brief as received |
