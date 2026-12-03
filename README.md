# Port Calder Rental Registry

An internal tool for the Port Calder Rental Housing Office for managing rental properties, units, annual registration fees, and payments.

Staff can see what each property and unit owes, track fee statuses, record payments, and identify who entered each payment.

**Tech stack:** React, TypeScript, Vite, Tailwind CSS, Django, Django REST Framework, PostgreSQL, Docker Compose, and GitHub Actions.

**Deployment:** Vercel (frontend), Render (backend), and Neon (database).

---

## Features at a Glance

| Area | Available functionality |
|---|---|
| Properties | Browse properties, search by address, and view unit counts and outstanding balances. |
| Units and fees | View units under a property and each unit's annual fee breakdown. |
| Payments | Record full or partial payments and view a unit's payment history. |
| Registry management | Add properties and units, including their annual fees. |
| Import | Upload registry data from a JSON file using the provided import page. |
| Access and security | Staff sign-in, sign-out, login throttling, and field-level validation messages. |
| Accessibility | Labelled fields, full keyboard use, errors and confirmations announced to screen readers, and status always shown as text. |
| Activity tracking | Track important actions and identify who recorded each payment. |

## Production Demo

**Application:** [Open Port Calder Rental Registry](https://port-calder-registry-by-franchesco.vercel.app)  
**API health check:** [Check backend status](https://port-calder-registry-api.onrender.com/api/health/)

The backend runs on a free plan and may sleep when idle. **The first request after inactivity can take about a minute.**

### Demo accounts

| Username | Password |
|---|---|
| `user1` | `Calder-Demo-2026` |
| `user2` | `Calder-Demo-2026` |

### Try the main payment workflow

1. Open the application and sign in with either demo account.
2. The initial list contains three seed properties: **120 Oak Street**, **48 Harbor View Road**, and **7 Calder Mill Lane**. Balances may change as people test the app, and additional properties may appear.
3. Open a property showing **Overdue**, then open a unit that has an **Overdue** fee.
4. Select **Record payment**, choose **Full amount**, and save.
5. Confirm that the fee status changes to **Paid** and its outstanding balance decreases.
6. Try entering `0` or an amount greater than the remaining balance. The form displays the validation message beside the relevant field.
7. Open **View payment history** and confirm that the new payment appears with the account that recorded it (for example, `user1`).

### How production is set up

| Part | Where it runs | Details |
|---|---|---|
| Frontend | Vercel | The `frontend/` folder, built with Vite. It talks to the API through the `VITE_API_URL` setting. |
| Backend API | Render (Docker, Oregon) | Built from `backend/Dockerfile` as described in `render.yaml`. Health check: `/api/health/`. |
| Database | Neon PostgreSQL (free tier, AWS us-west-2) | A free tier that does not expire. The app connects over SSL to the direct (not pooled) host. |

- **Deploys:** each push to `main` redeploys both the frontend and the backend. The tests run in GitHub Actions on every push.
- **Startup:** the API checks its settings first and refuses to start with an unsafe one (a missing secret key, a wildcard CORS origin, or the local demo password). It then applies the migrations, loads the seed data (safe to repeat), creates the demo users and starts the server.
- **Settings:** they are environment variables set in the Render dashboard, and no secret is in the repository. The names are in `render.yaml` and `.env.example`.
- **Shared data:** everything entered on the production site stays. Balances you see may differ from the seed if someone already recorded payments or added properties.
- **Demo accounts:** the production password above is different from the local one (`1234`).
- **Sleeping backend:** the free Render plan sleeps after about 15 minutes without a request, which is why the first request after a pause is slow.

---

## User Guide

This section explains how to use the application after signing in.

### 1. Sign in and sign out

- Enter your username and password on the sign-in page, then select **Sign in**.
- After a successful sign-in, the properties list opens.
- To sign out, select **Sign out** in the sidebar. On a phone, open the menu first.

Incorrect credentials display an error. Repeated attempts are throttled.

### 2. Browse and search properties

1. Open the properties list.
2. Enter an address in **Search property address** to filter the list.
3. Review each property's address, unit count, outstanding balance, and any overdue amount.

An **Overdue** amount indicates that at least one fee has passed its due date and still has a balance.

### 3. View a property's units

1. Select a property from the list.
2. Review the units displayed under that property.
3. Use the status dropdown above the units to filter them.
4. Select a unit to expand its details. Only one unit is expanded at a time.

The unit panel shows its overall status, fee coverage years, and total outstanding balance.

### 4. Understand annual registration fees

The **Annual fee breakdown** shows each fee associated with a unit:

| Field | Meaning |
|---|---|
| Year | Registration year the fee applies to. |
| Due date | Date the fee is due. |
| Fee | Total amount charged for that year. |
| Paid | Total payments recorded against that fee. |
| Balance | Amount still outstanding. |
| Status | Current payment state of the fee. |

Fee statuses mean:

| Status | Meaning |
|---|---|
| **Paid** | The fee is fully paid. |
| **Partly paid** | A payment has been made, but the fee is not fully paid and is not overdue. |
| **Unpaid** | No payment has been made and the fee is not overdue. |
| **Overdue** | The due date has passed and the fee is not fully paid. A fee due today becomes overdue the following day. |

A unit or property shows one status for all of its fees: **Overdue** if any fee is overdue, **Paid** if nothing is owed, **Partly paid** if something has been paid and something is still owed, and **Unpaid** otherwise. For example, a unit with one paid fee and one unpaid fee shows **Partly paid**. Amounts are displayed in dollars.

### 5. Record a payment

1. Expand the relevant unit.
2. Find the annual fee with an outstanding balance.
3. Select **Record payment**.
4. Enter the amount and received date.
5. Choose a payment method: **Check**, **Cash**, or **Card**.
6. Add a reference if needed.
7. Save the payment.

The application validates the submitted values. If the input is invalid, the relevant field displays an error. After a successful payment, the fee's paid amount, remaining balance, and status update.

Payments are recorded against a specific annual fee. The application does not treat one payment as an automatic credit across multiple registration years.

### 6. View payment history

1. Expand a unit.
2. Select **View payment history**.
3. Review the payment date, registration year, method, reference, amount, and staff account that recorded each payment.

The history combines the unit's payments across its annual fees.

### 7. Add a unit

1. Open the relevant property.
2. Select the **+** button beside **Units**.
3. Enter the unit label and configure its annual fees.
4. Save the unit.

The new unit opens with its configured fees. Fees with no payments start as **Unpaid**, unless their due dates have already passed.

### 8. Add a property

1. Open the properties list.
2. Select **Add property**.
3. Enter the property address, its units, and the annual fees.
4. Save the property.

The configured fees are applied to every unit included in the new property.

### 9. Import registry data

1. Open **Import**.
2. Select a `.json` file in the registry seed format.
3. Select **Upload**.
4. Review the import result.

A successful import displays counts. If validation fails, the page shows the problems and their locations. The import is all-or-nothing: no data is saved when the upload fails.

### Annual fees on new units

The add forms start with the usual fees that are still ahead. You can edit, add, or remove fee rows. If a due date is already in the past, the form warns you and the fee starts with an **Overdue** status.

---

## Accessibility

The brief's accessibility basics are implemented:

- **Labels:** every form field has a label. Required fields are marked, and each error message is tied to its field, so a screen reader reads it with the field.
- **Errors are announced:** when a form is invalid, a summary alert lists the problems and the focus moves to the first field with one. This covers errors found in the browser and errors returned by the server. Confirmations, filter counts, and rows added or removed in the add forms are announced as status messages.
- **Keyboard:** everything works without a mouse. Dialogs keep the focus inside them, Escape closes them and returns the focus to the button that opened them, and there is a "Skip to main content" link. After moving to another page, the focus goes to the page heading. After a save, it goes to the confirmation message.
- **Status as text:** a fee's status is always written in words (Paid, Partly paid, Unpaid, Overdue), never shown by color alone. The text colors measure at least 4.5:1 contrast.

**How I checked it.** I reviewed the forms and their messages with Claude Code, fixed the gaps it found, then ran 95 automated checks in real Chrome across every screen: sign in, add property, add unit, record payment, import, page not found and the phone layout. They read the browser's accessibility tree (each field's name, description, invalid and required state), where the focus lands, which alerts and status messages appear, the keyboard focus trap, and the contrast of the rendered text.

**What I did not test.** I ran out of time to test with VoiceOver or any real screen reader. So I can confirm that the right information is exposed to assistive technology, but not exactly how a screen reader speaks it. The things I would listen for first are an alert and a focus change happening at the same moment, and whether the confirmation after a save is read.

## Optional Requirements Checklist

The following items are optional in the take-home brief. The checklist indicates whether each one is included in this implementation.

- [ ] Frontend test of the payment form
- [x] Payment history for each unit on the property screen
- [x] Deployment to a free hosting tier
- [x] Filter units by status and search properties by address
- [x] Staff sign-in
- [x] Record who entered each payment and when
- [x] Add a property and its units from the UI
- [ ] Generate next year's fees for every unit

**Additional functionality:** The application also includes a registry file upload page and editable annual fees when adding a property or unit.

---

## API Reference

All endpoints use the `/api/` base path. Requests require the header `Authorization: Token <token>`, except for the health check and login endpoints.

### Health check

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health/` | Checks whether the application and database are available. No token required. |

### Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/auth/login/` | Exchanges a username and password for an authentication token. |
| `POST` | `/api/auth/logout/` | Invalidates the current token. |
| `GET` | `/api/auth/me/` | Returns the currently signed-in user. |

### Properties and units

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/properties/` | Returns the property list, including unit counts, balances, and statuses. Supports the optional `?search=` query parameter to filter by address. |
| `POST` | `/api/properties/` | Creates a property with its units and annual fees. |
| `GET` | `/api/properties/{id}/` | Returns a property's details, units, fees, statuses, and payment history. |
| `POST` | `/api/properties/{id}/units/` | Adds a unit and its annual fees to an existing property. |

### Fees and payments

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/fee-schedule/` | Returns the default fees used to pre-fill the add-property and add-unit forms. |
| `POST` | `/api/fees/{id}/payments/` | Records a payment against a specific fee and returns the payment details and updated fee balance. |

### Import

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/import/` | Uploads a registry JSON file using multipart form data with the field name `file`. Maximum file size: 1 MB. |

### API response notes

Errors use a consistent response structure:

```json
{
  "error": {
    "code": "...",
    "message": "...",
    "request_id": "...",
    "fields": {}
  }
}
```

Money values are returned as strings with two decimal places, for example `"250.00"`.

---

## Local Development

### Requirements

- Docker
- Docker Compose v2

No separate frontend, backend, or PostgreSQL installation is required.

### Start the application

From the project root, run:

```bash
docker compose up
```

On the first run, Docker builds the images. The startup process launches the database, applies migrations, loads the seed data, creates the demo users, and starts the API and frontend.

### Local application URLs

| Service | URL | Description |
|---|---|---|
| Frontend | [http://localhost:54173](http://localhost:54173) | Open the application in your browser. |
| Backend API | [http://localhost:54800/api/](http://localhost:54800/api/) | API base URL. |
| API health check | [http://localhost:54800/api/health/](http://localhost:54800/api/health/) | Check backend and database availability. |

The ports are intentionally non-default to avoid conflicts with other local services:

- Frontend: `54173`
- Backend: `54800`
- PostgreSQL: `54329`

To change them, copy `.env.example` to `.env` and set `FRONTEND_HOST_PORT`, `BACKEND_HOST_PORT` or `POSTGRES_HOST_PORT`. If you change the frontend or backend port, also update `CORS_ALLOWED_ORIGINS` (the frontend URL) and `VITE_API_URL` (the backend URL) in the same file, so they match the new ports. Otherwise sign-in is blocked.

### Local demo accounts

| Username | Password |
|---|---|
| `user1` | `1234` |
| `user2` | `1234` |

These are local development credentials. They are different from the production demo credentials.

### Connect to the local database

Use the following settings in TablePlus, DBeaver, DataGrip, or another PostgreSQL client:

| Setting | Value |
|---|---|
| Host | `localhost` |
| Port | `54329` |
| Database | `registry` |
| Username | `registry` |
| Password | `registry` |

The database port is exposed on your local machine at `54329`, not the default PostgreSQL port `5432`. You can change it using `POSTGRES_HOST_PORT` in `.env`.

You can also open a PostgreSQL shell directly inside the database container:

```bash
docker compose exec db psql -U registry -d registry
```

The main application tables are `properties`, `units`, `fees`, `fee_balances`, and `payments`, alongside Django's `auth_user` table. The user who recorded a payment is stored in `payments.created_by_id`.

For sample SQL queries, see [docs/BACKEND.md](docs/BACKEND.md), section 3.1.

### Useful Docker commands

| Command | Purpose |
|---|---|
| `docker compose ps` | Shows the status of the containers. |
| `docker compose logs -f backend` | Follows backend logs. |
| `docker compose stop` | Stops the containers while keeping the data. |
| `docker compose up -d` | Starts the application in the background. |
| `docker compose restart backend` | Restarts only the backend container. |
| `docker compose down -v` | Removes the containers and volumes, including database data. The next startup creates a clean database and reloads the seed data. |

To customize local settings, copy `.env.example` to `.env` and edit the values there.

---

## Application Logs and Monitoring

Application logs are written as single-line `key=value` entries. For example:

```text
time=2026-12-03T03:39:22Z level=INFO process=request event=completed request_id=req_519e05fd54b8 user=user1 method=GET path=/api/properties/ status=200 duration_ms=55
```

Each log line includes `process`, `event`, `request_id`, and `user`. Log entries from the same request share a `request_id`. The same ID is also returned in the `X-Request-ID` response header.

### Logged activities

| Action | Log events | Information recorded |
|---|---|---|
| Sign in | `auth login_succeeded`, `auth login_failed`, `auth throttled` | Failed attempts include the attempted username and reason. |
| Sign out | `auth logout` | Identifies the user who signed out. |
| Record payment | `payment recorded`, `payment rejected` | Includes the user, fee ID, amount, method, and new balance. Rejections include the fields that failed validation. |
| Add property | `registry property_added` | Includes the user, property ID and code, number of units, and number of fees. |
| Add unit | `registry unit_added` | Includes the user, property ID, unit ID, and number of fees. |
| Import | `import started`, `import finished`, `import failed` | Includes the user, source and import counts, or the number of problems. |
| Every request | `request completed` | Includes the user, HTTP method, path, status code, and request duration. |

Passwords, tokens, and request bodies are never logged.

### Where to view logs

**Production (Render)**

1. Open the [Render Dashboard](https://dashboard.render.com/).
2. Select the `port-calder-registry-api` service.
3. Open **Logs**.
4. Search for `user=user1` to follow one user's activity, `process=payment` to find payment events, or a specific `request_id` to follow a request.

**Local development**

```bash
docker compose logs -f backend
```

For more information, see the [Render logs documentation](https://render.com/docs/logging).

---

## Running Tests

Run the backend test suite against PostgreSQL:

```bash
docker compose run --rm --entrypoint "python manage.py" backend test registry
```

This runs **131 backend tests**, covering:

- Balance and fee-status calculations, including split payments that require exact decimal arithmetic.
- Payment validation: amount, overpayment, date, method, and reference.
- Property and unit creation, including default and configured fees.
- API response formats, sign-in, tokens, and login throttling.
- Import behavior: all-or-nothing processing, repeated uploads, and conflicts.
- Startup safety checks and application logging.

There are currently no frontend tests.

GitHub Actions runs the backend tests on every push, along with a production-settings check, frontend type check and build, and backend image build.

To run the frontend type check locally:

```bash
docker compose exec frontend npm run typecheck
```

---

## Project Structure

| Path | Description |
|---|---|
| `backend/registry/` | Django application: models, views, serializers, URLs, startup checks, and logging. |
| `backend/registry/services/` | Business logic for balances, payments, registration, and import. |
| `backend/registry/tests/` | Backend test suite. |
| `backend/config/` | Django settings and configuration. |
| `frontend/src/pages/` | Application pages. |
| `frontend/src/components/` | Dialogs, cards, and reusable UI components. |
| `frontend/src/api/` | Frontend API client. |
| `seed/registry.json` | Data loaded during initial setup. |
| `docs/` | Business, backend, and frontend documentation. |
| `docker-compose.yml`, `render.yaml` | Local Docker setup and Render deployment configuration. |
| `.github/workflows/ci.yml` | GitHub Actions workflow. |

### Additional documentation

- [DESIGN.md](DESIGN.md) – design decisions and production plan.
- [docs/BUSINESS.md](docs/BUSINESS.md) – business rules.
- [docs/BACKEND.md](docs/BACKEND.md) – backend details.
- [docs/FRONTEND.md](docs/FRONTEND.md) – frontend details: screens, behavior and accessibility.
- [docs/CODING_STYLE.md](docs/CODING_STYLE.md) – the code style used in this repository: small functions per business step, descriptive names, and comments that explain why.
- [materials/](materials) – the take-home brief, exactly as received.
- [AI_NOTES.md](AI_NOTES.md) – AI tools and development notes.

---

## Future Improvements

1. Add idempotency keys to payment creation so retried requests cannot record duplicate payments.
2. Add roles, token expiry, and a shared login rate limit before real-world use.
3. Move property totals into SQL aggregates and add pagination as the dataset grows.
4. Confirm the office's actual time zone. It determines when a fee becomes overdue; the current default is `America/New_York`.

## Time Spent

Approximately 7–9 hours

This is a rough estimate based on the timestamps of my project conversations. I counted the time between messages and treated gaps longer than 20 minutes as breaks. It may not represent my exact hands-on working time, since some of the time also included waiting for builds and tests.

I was also balancing this task with my regular work, so I made the best use of the time I had available. The original brief suggested around 2 hours, but I spent additional time on optional features, improving the user experience, and deploying the application so it could be tested without requiring a local setup.

My estimated time breakdown:

- Planning and design: ~2 hours
- Core development (backend, tests, Docker, CI, and frontend): ~2.5–3 hours
- UI polish and additional features: ~1 hour
- Deployment, documentation, and fixes: ~1.5–2 hours
