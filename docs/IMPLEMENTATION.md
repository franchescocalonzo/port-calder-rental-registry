# IMPLEMENTATION.md: Build plan, start to finish

Part of the design set. Overview: [DESIGN.md](../DESIGN.md). What we build: [BACKEND.md](BACKEND.md) and [FRONTEND.md](FRONTEND.md). Why: [BUSINESS.md](BUSINESS.md). Code rules: [CODING_STYLE.md](CODING_STYLE.md).

Status: built and deployed. A box is ticked when the step is done and checked. Still open: 9.5 (a pass with a real screen reader such as VoiceOver, which was not done, so screen reader support was checked through the browser's accessibility tree only) and 11.5 (sharing the repo, which waits for the owner).

## 1. Working rules

- **Commit as we go, never squash.** One commit per step or small group of steps, in the order below. The brief reads the git history.
- **Only commit when asked.** Commits are authored by the repo owner only, with no AI attribution.
- **Follow [CODING_STYLE.md](CODING_STYLE.md)**: one small function per business step, numbered "why" comments on each business operation, docstrings, readability over cleverness.
- **Ask before adding any package** that is not in section 4.
- **Docs stay true.** If a step changes the design, update `DESIGN.md` or the matching doc in the same commit.
- **`AI_NOTES.md` is updated once, near the end** (phase 11), not after every code change.

## 2. Priorities

1. **Required items first:** seed loads, properties list, property screen, record payment with validation, backend tests, one-command start, CI, accessibility.
2. **Planned optional items next:** sign-in, who entered a payment, payment history, search and status filter, manual upload page, not-found page. Most are built into phases 3 to 8.
3. **Deploy** (phase 10).
4. **README and final review** (phase 11).

If something has to be cut, the order is in [DESIGN.md](../DESIGN.md) section 10: deploy first, then the status filter, then payment history. Sign-in and `created_by` stay, because every endpoint depends on them. Whatever is left out goes under "what I'd do next" in the README.

## 3. Phases

### Phase 1. Backend foundation

Goal: a Django project that starts safely, logs in one format, and answers errors in one shape.

- [x] 1.1 Create `backend/` with Django, `config/` settings, and the `registry` app. Settings read everything from environment variables. `DJANGO_DEBUG` defaults to off. `USE_TZ = True`, time zone from `REGISTRY_TIME_ZONE` (default `America/New_York`, named only in settings). JSON renderer only. No Django admin.
- [x] 1.2 `requirements.txt` with pinned versions (section 4).
- [x] 1.3 Models and migrations: Property, Unit, Fee, FeeBalance, Payment, with the constraints in [BACKEND.md](BACKEND.md) section 3.
- [x] 1.4 `logs.py` (`log_event()` and the `key=value` formatter) and `middleware.py` (request id, `X-Request-ID` header, one `request` line per request).
- [x] 1.5 `exceptions.py` (`ServiceValidationError` and the one error handler) so every error has the standard shape.
- [x] 1.6 `checks.py` (unsafe production settings stop the app) and the `GET /api/health/` endpoint.
- [x] 1.7 CORS settings (`django-cors-headers`, expose `X-Request-ID`).

Done when: `manage.py check` passes, migrations apply on PostgreSQL, `/api/health/` returns `{"status": "ok"}`, and a bad URL returns the standard `404` body with a request id.

Commit: `Add backend foundation: settings, models, logging, error handling`

### Phase 2. Business logic and seed

Goal: all rules live in `services/`, and the seed file loads correctly.

- [x] 2.1 `services/balances.py`: `current_date()` (with the `REGISTRY_TODAY` override), balance, status, and the shared overdue queryset filter.
- [x] 2.2 `services/payments.py`: `record_payment()` in one transaction. Steps: lock the `FeeBalance` row, validate, insert the payment, add to `amount_paid`. Numbered "why" comments on each step.
- [x] 2.3 `services/importing.py`: validate the whole file first with locations, then write inside one `transaction.atomic()`. Duplicate payments are skipped. Conflicting fees are errors.
- [x] 2.4 Management commands: `seed_registry`, `seed_demo_users`, `rebuild_balances`.

Done when: running `seed_registry` twice gives the same data. Property totals are 936.00, 780.00 and 1036.00. P1/1B 2026 is `paid`. `rebuild_balances` reports no drift.

Commit: `Add business services and seed commands`

### Phase 3. API and sign-in

Goal: every endpoint in [BACKEND.md](BACKEND.md) section 5 works with the standard responses.

- [x] 3.1 Auth: token login, logout, `me`. `IsAuthenticated` by default. Login rate limit (10 per minute).
- [x] 3.2 `GET /api/properties/` with `?search=`. One SQL query over fees and balances. Response `{ count, results }`.
- [x] 3.3 `GET /api/properties/{id}/` with units, fees, balances, status and payment history (`select_related`, one prefetch).
- [x] 3.4 `POST /api/fees/{fee_id}/payments/`. `created_by` set from the signed-in user.
- [x] 3.5 `POST /api/import/` (multipart, 1 MB cap, standard errors with locations).
- [x] 3.6 Serializers and views stay thin: parse, call a service, return.

Done when: each endpoint returns the documented shape for success and for bad input, and a request without a token gets `401`.

Commit: `Add API endpoints, auth and import`

### Phase 4. Backend tests (required)

Goal: the payment rules and the balance math are proven. Cases are listed in [BACKEND.md](BACKEND.md) section 8.

- [x] 4.1 Balance math and status (including 30.04 + 70.07 + 149.89 = 250.00, due date versus day after).
- [x] 4.2 Dates and time zone, property totals for the seed data.
- [x] 4.3 Payment rules (zero, negative, extra decimals, overpayment, future date, bad method, long reference).
- [x] 4.4 Response format, auth, `created_by` ignored from the body, login throttle.
- [x] 4.5 Query count, balance table matches ledger, import behavior, search, health, startup checks, logging.

Done when: `python manage.py test` passes on PostgreSQL from a clean database.

Commit: `Add backend tests for payment rules, balances and API`

### Phase 5. Docker and one-command start (required)

- [x] 5.1 `backend/Dockerfile` (slim Python image, non-root user, `PYTHONUNBUFFERED=1`) and `entrypoint.sh` (checks, wait for the database, migrate, seed, serve on `$PORT`).
- [x] 5.2 `docker-compose.yml` (`db`, `backend`, `frontend`) with a database healthcheck.
- [x] 5.3 `.env.example` with documented local defaults.

Done when: `docker compose up` on a clean machine starts the database, runs migrations, loads the seed and creates the demo users with no other command. It works on Apple Silicon, and the images are multi-arch for x86 Linux.

Commit: `Add Docker setup and one-command start`

### Phase 6. Continuous integration (required)

- [x] 6.1 `.github/workflows/ci.yml`, backend job: PostgreSQL service, install, `check`, `check --deploy` with a production-like environment, `test`.
- [x] 6.2 Frontend job (added once phase 7 exists): install, type check, build.

Done when: a push to GitHub shows the workflow green.

Commit: `Add GitHub Actions workflow`

### Phase 7. Frontend foundation

Goal: a styled, signed-in shell that can call the API.

- [x] 7.1 Create `frontend/` with Vite, React and TypeScript. Add Tailwind and the design tokens in `src/index.css` (shadcn-style names).
- [x] 7.2 `components/ui/`: Button, Input, Label, Select, Dialog (native `<dialog>`), Table, Badge, Card, Alert.
- [x] 7.3 `api/request()` wrapper: base URL, token header, empty `204` bodies, the standard error object, `FormData` uploads.
- [x] 7.4 `auth/`: token storage, route guard, `401` handling, sign out.
- [x] 7.5 Router with all routes and the not-found page. `schemas/` and `lib/` helpers (money, date strings, status labels, payment method options).
- [x] 7.6 `vercel.json` rewrite.

Done when: the app builds, `tsc` has no errors, and the guard sends a signed-out visitor to `/login`.

Commit: `Add frontend foundation: shell, UI building blocks, API client, auth`

### Phase 8. Frontend screens

Goal: every screen in [FRONTEND.md](FRONTEND.md) section 4, responsive from 360px up.

- [x] 8.1 Sign-in page with its Zod schema and server errors.
- [x] 8.2 Properties list: table on large screens, cards on phones, address search.
- [x] 8.3 Property detail: units and fees, text statuses, status filter, payment history toggle.
- [x] 8.4 Record payment dialog: Zod schema, server field errors beside the fields, method dropdown with no default, refetch on success, Save disabled while sending.
- [x] 8.5 Import page: file input, counts on success, error list with locations on failure.
- [x] 8.6 Loading and error states on every page. Not-found page.

Done when: the full flow works against the running backend: sign in, open a property, record a valid payment and see the balance and status change, see an overpayment rejected beside the amount field, upload the seed file and see "0 created, 15 skipped".

Commit: `Add screens: properties, property detail, payments, import`

### Phase 9. Accessibility and responsive pass (required)

- [x] 9.1 Every field has a label. Errors use `aria-describedby`, `aria-invalid` and a `role="alert"` region.
- [x] 9.2 Keyboard only: sign in, record a payment, upload a file. Focus moves into the dialog and returns on close. Escape closes it.
- [x] 9.3 Status is always text. Check contrast.
- [x] 9.4 Check at 360px, 768px and 1280px with no horizontal page scroll.
- [ ] 9.5 Listen to the errors with a screen reader.

Done when: all five checks pass.

Commit: `Fix accessibility and responsive issues from manual checks`

### Phase 10. Deploy (optional)

- [x] 10.1 Create the managed Postgres (a non-expiring free tier, checked at the time) in the same region as Render.
- [x] 10.2 Write `render.yaml` (Docker, health check `/api/health/`, secrets set in the dashboard). Check field names against the Blueprint reference.
- [x] 10.3 Deploy the backend on Render and check `/api/health/`.
- [x] 10.4 Deploy the frontend on Vercel (root `frontend/`, `VITE_API_URL` set to the Render URL).
- [x] 10.5 Set `CORS_ALLOWED_ORIGINS` on Render to the Vercel production URL and redeploy.
- [x] 10.6 Smoke test: health, sign in as a demo user, list, record a payment.

Done when: the smoke test passes on the live URLs. The runbook is in [DESIGN.md](../DESIGN.md) section 8.

Commit: `Add Render Blueprint and deployment settings`

### Phase 11. Final docs and review

- [x] 11.1 Write the root `README.md`: how to run (one command), demo users, what is done, what was cut, what I'd do next, live URLs and the cold-start note, and how long it really took.
- [x] 11.2 Update `AI_NOTES.md` once, with the real examples, tests run and checks done.
- [x] 11.3 Update `DESIGN.md` and the docs for anything that changed while building.
- [x] 11.4 Final review against the brief's required list and the checks in section 5 below.
- [ ] 11.5 Share the private repo with the reviewer, only when the owner says so.

Commit: `Add README and final notes`

## 4. Packages (all approved)

| Where | Packages |
|---|---|
| Backend | `Django`, `djangorestframework`, `psycopg[binary]`, `django-cors-headers`, `gunicorn` |
| Frontend | `react`, `react-dom`, `react-router-dom`, `zod`, `typescript`, `vite`, `@vitejs/plugin-react`, `tailwindcss` (and Tailwind's Vite plugin if its current version needs it) |

Anything else needs the owner's approval first. Versions are pinned when added.

## 5. End-to-end checks (before calling it done)

Run from a clean checkout with `docker compose up`.

| # | Check | Expected |
|---|---|---|
| 1 | Properties list | 120 Oak Street 936.00, 48 Harbor View Road 780.00, 7 Calder Mill Lane 1036.00 |
| 2 | Overdue 2026 fees | P1 / 2A, P2 / A, P3 / 202 show "Overdue" |
| 3 | P1 / 1B 2026 | "Paid" (three payments add up to exactly 250.00) |
| 4 | Valid payment | Balance and status update without a reload. History shows who entered it. |
| 5 | Overpayment, zero, future date, no method | Rejected, with the message beside the right field |
| 6 | Two users | `user1` and `user2` each record a payment, and the history shows each name |
| 7 | No token | API returns `401` in the standard error shape |
| 8 | Upload the seed file | 0 created, 15 skipped. A broken file saves nothing and lists the problems. |
| 9 | Restart the stack | No duplicate data. No errors in the logs. |
| 10 | Support trace | The `request_id` in an error finds every log line for that request |
| 11 | Backend tests and CI | Green locally and on GitHub |
| 12 | Keyboard and screen reader | Payment form and upload work without a mouse. Errors are announced. |

## 6. Risks and how we handle them

| Risk | Handling |
|---|---|
| The scope is large | Required items first, then the cut order in section 2. Document what is left. |
| Float or rounding bugs in money | `DecimalField` and `Decimal` everywhere. The 250.00 case is a test. |
| Balance table drifts from the ledger | One write path inside the payment transaction, `rebuild_balances`, and a test. |
| "Overdue" changes with the calendar | Tests pin the date with `REGISTRY_TODAY`. The app refuses to start with it set in production. |
| First Render request is slow (free tier sleeps) | README warns reviewers. Startup stays quick and idempotent. |
| Free database expires | Use a non-expiring managed Postgres instead of Render's free one. |
| CORS blocks the deployed frontend | Set `CORS_ALLOWED_ORIGINS` to the exact Vercel production URL (runbook step 4). |
| Docker image fails on Apple Silicon or x86 | Official multi-arch base images only. Test on the local machine. CI runs on x86. |

## 7. Open items to settle while building

- The office's real time zone (the default is `America/New_York` until confirmed).
- The free managed Postgres to use, confirmed when we deploy.
- Render Blueprint field names, checked against the reference when writing `render.yaml`.
- Whether the payment method dropdown copy and labels need changes after trying it.
