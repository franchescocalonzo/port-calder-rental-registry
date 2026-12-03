# BACKEND.md: Backend design

Part of the design set. Overview: [DESIGN.md](../DESIGN.md). Business rules in plain words: [BUSINESS.md](BUSINESS.md). The UI that consumes this API: [FRONTEND.md](FRONTEND.md).

## 1. Stack

Python, Django, Django REST Framework, Django ORM, PostgreSQL.

Dependencies (kept small):

- `Django`, `djangorestframework`, `psycopg[binary]`
- Built into DRF (no new package): `rest_framework.authtoken` for sign-in tokens, DRF throttling for the login limit
- Approved: `django-cors-headers` (CORS) and `gunicorn` (production server)
- Versions are pinned in `requirements.txt`.

Deliberately not used:

- **Django admin** is not installed. Users are created by a command only, which keeps the attack surface small.
- **DRF's browsable API** is off. The API renders JSON only, so no static files and no `whitenoise` are needed.

## 2. Structure

```
backend/
├── manage.py
├── requirements.txt
├── Dockerfile
├── entrypoint.sh                # startup order: checks, wait for DB, migrate, seed, serve
├── gunicorn.conf.py             # the production server settings (port, workers and threads, startup log line)
├── config/                      # Django project: settings, urls, wsgi
└── registry/                    # Single Django app
    ├── models.py                # Property, Unit, Fee, FeeBalance, Payment
    ├── services/                # Business logic (no HTTP here)
    │   ├── parsing.py           # turns untrusted input into clean values (amounts, dates, text)
    │   ├── balances.py          # current_date(), balance, status, property totals, rebuild_balances
    │   ├── properties.py        # loads one property with units, fees and payment history
    │   ├── registration.py      # adds a property or a unit, with the annual fees still ahead
    │   ├── payments.py          # validate and record a payment
    │   └── importing.py         # validate and import a registry file (seed and upload)
    ├── authentication.py        # token authentication that also tags log lines with the user
    ├── exceptions.py            # ServiceValidationError + the one API error handler
    ├── checks.py                # startup safety checks (see 6.1)
    ├── logs.py                  # log_event() helper and the key=value formatter (see 6.2)
    ├── middleware.py            # creates the request id and logs one line per request
    ├── serializers.py           # Shape input and output only
    ├── views.py                 # Thin: parse request, call service, return response
    ├── urls.py
    ├── management/commands/seed_registry.py   # runs importing.py on seed/registry.json
    ├── management/commands/seed_demo_users.py # creates the demo staff users
    ├── management/commands/rebuild_balances.py # recalculates balances from the payments ledger
    ├── management/commands/wait_for_database.py # waits until the database accepts connections
    ├── management/commands/announce_startup.py  # writes the startup log lines used by entrypoint.sh
    └── tests/
```

Rules for the structure:

- **Business logic lives in `services/`.** Views and serializers don't hold rules.
- Views parse the request, call a service, and return the result.
- Services don't know about HTTP. They take plain values and raise `ServiceValidationError` with a message per field.
- No database queries inside serializers (see 4.7).

## 3. Data model

```
Property 1───* Unit 1───* Fee 1───* Payment *───1 User (created_by)
                          └── 1───1 FeeBalance
```

| Model (table) | Fields | Constraints |
|---|---|---|
| Property (`properties`) | `code` (e.g. "P1", from seed), `address` | `code` unique, `address` unique |
| Unit (`units`) | `property` (FK), `label` | unique (`property`, `label`) |
| Fee (`fees`) | `unit` (FK), `year`, `amount` Decimal(10,2), `due_date` (date) | unique (`unit`, `year`); `amount` > 0 |
| FeeBalance (`fee_balances`) | `fee` (one-to-one, primary key), `amount_paid` Decimal(10,2) default 0, `updated_at` | `amount_paid` >= 0 |
| Payment (`payments`) | `fee` (FK, `PROTECT`), `amount` Decimal(10,2), `received_on` (date), `method` (check, cash, card), `reference` (blank allowed), `created_at` (timestamp), `created_by` (FK to the Django `User`, nullable, `PROTECT`) | `amount` > 0 |

Notes:

- All money is `DecimalField`. Never float.
- The **payments table is the ledger** and the source of truth. `FeeBalance.amount_paid` is a running total kept in step with it (see 4.7), so screens never sum the ledger.
- Balance (`amount − amount_paid`) and **status are derived**. Status is never stored, because "overdue" depends on today's date.
- Payments are append-only for now: no edit or delete.
- `Payment.fee` uses `PROTECT` so a fee with payments can't be deleted by accident.
- `Payment.created_by` stores the user id of whoever entered the payment. It is set by the server from the signed-in user, never from the request body. It is null only for payments loaded by the startup seed. `PROTECT` stops a user who entered payments from being deleted.
- `method` uses Django `TextChoices`. Models define `Meta.ordering` and `__str__`. Migrations are committed.
- Foreign keys and the unique constraints give the indexes the queries need.

### 3.1 Table names and how to query the database

The names in the model table above are the **model** names (the Python classes). The **tables** in PostgreSQL have standard SQL names: plural and `snake_case`. They are set with `db_table` on each model and applied by migration `0002_standard_table_names`.

| Model | Table | Columns |
|---|---|---|
| Property | `properties` | `id`, `code`, `address` |
| Unit | `units` | `id`, `property_id` (to `properties.id`), `label` |
| Fee | `fees` | `id`, `unit_id` (to `units.id`), `year`, `amount`, `due_date` |
| FeeBalance | `fee_balances` | `fee_id` (primary key, to `fees.id`), `amount_paid`, `updated_at` |
| Payment | `payments` | `id`, `fee_id` (to `fees.id`), `amount`, `received_on`, `method`, `reference`, `created_at`, `created_by_id` (to `auth_user.id`, can be null) |
| User (from Django) | `auth_user` | `id`, `username`, and Django's own columns |
| Token (from Django) | `authtoken_token` | `key`, `user_id` (to `auth_user.id`), `created` |

Django's own tables (`auth_user`, `authtoken_token`, `django_migrations`...) keep their names. A foreign key column is named `<field>_id`, which is Django's usual convention.

**Who recorded a payment** is `payments.created_by_id`, joined to `auth_user.username`. It is empty for payments loaded by the startup seed. `payments.created_at` is when it was saved.

Open a SQL prompt (the app must be running):

```
docker compose exec db psql -U registry -d registry
```

Useful queries:

```sql
-- Properties with their unit count
select p.code, p.address, count(u.id) as units
from properties p left join units u on u.property_id = p.id
group by p.id order by p.id;

-- Every fee: amount, paid, balance
select p.code, u.label, f.year, f.amount, b.amount_paid, f.amount - b.amount_paid as balance, f.due_date
from fees f
join units u on u.id = f.unit_id
join properties p on p.id = u.property_id
join fee_balances b on b.fee_id = f.id
order by p.code, u.label, f.year;

-- Payments, newest first, with who recorded each one
select pay.id, p.code, u.label, f.year, pay.amount, pay.received_on, pay.method, pay.reference,
       usr.username as recorded_by, pay.created_at
from payments pay
join fees f on f.id = pay.fee_id
join units u on u.id = f.unit_id
join properties p on p.id = u.property_id
left join auth_user usr on usr.id = pay.created_by_id
order by pay.id desc;

-- Check that the running balances match the payments (no rows means they agree)
select f.id as fee_id
from fees f join fee_balances b on b.fee_id = f.id
where b.amount_paid <> coalesce((select sum(amount) from payments where fee_id = f.id), 0);
```

## 4. Business logic

### 4.1 Balance and status (`services/balances.py`)

For a fee, on a given "today" (see 4.6):

- `amount_paid` = the fee's `FeeBalance.amount_paid` (always equal to the sum of its payments, see 4.7).
- `balance` = `amount` − `amount_paid`.
- Status, evaluated in this order:

| Condition | Status |
|---|---|
| `balance` == 0 | `paid` |
| `balance` > 0 and `due_date` < today | `overdue` |
| `0 < amount_paid < amount` | `partly_paid` |
| `amount_paid` == 0 | `unpaid` |

Overdue takes priority over partly paid and unpaid, matching the brief's definition. A fee is overdue only when `due_date` is strictly before today. On the due date itself it is not yet overdue.

### 4.2 Property totals

- `outstanding_balance`: sum of `balance` over all fees of all units in the property, including fees not yet due.
- `overdue_balance`: the part of that sum from fees whose status is overdue.

Both are calculated in the database from the fee and balance tables only (the payments table is not touched). The "overdue" condition (`due_date` before `current_date()` and a balance above zero) is written once, as a shared query condition (`overdue_condition` in `balances.py`), and the status function in the same file follows the same rule. A test checks that the SQL totals match the per-fee statuses for the seed data.

### 4.3 Recording a payment (`services/payments.py`)

Takes a fee id and the input. Returns the saved payment or raises `ServiceValidationError`.

| Field | Rule | Error field |
|---|---|---|
| `amount` | Required. Positive, max 2 decimal places. | `amount` |
| `amount` | Must not exceed the fee's remaining balance. | `amount` |
| `received_on` | Required. Valid ISO date. Not after `current_date()`. | `received_on` |
| `method` | Required. One of `check`, `cash`, `card`. | `method` |
| `reference` | Optional. Trimmed. Max 50 characters. | `reference` |
| fee | Must exist. | `404` |

Concurrency and balance update: inside one transaction, the fee's `FeeBalance` row is locked (`select_for_update`), the remaining balance is checked, the payment is inserted, and `amount_paid` is increased by the payment amount. Two staff members can't overpay the same fee at once, and a failed payment leaves the balance untouched.

### 4.4 Registry import (`services/importing.py`)

One service serves two entry points, so the rules live in one place:

- **Startup seed:** `python manage.py seed_registry` reads `seed/registry.json`.
- **Manual upload:** the frontend uploads a file in the same format (`POST /api/import/`).

Input format: exactly the shape of `seed/registry.json` (`exported_on`, `properties` with `units` and `fees`, and `payments`).

Steps:

1. **Parse and validate the whole file first** (structure, types, dates, amounts, methods), collecting every problem with its location, e.g. `payments[3].amount`.
2. **Write inside one `transaction.atomic()` block.** The import succeeds completely or fails completely. If anything fails, nothing is saved.
3. Properties, units and fees use `get_or_create` on natural keys (`code`; `property` + `label`; `unit` + `year`). If a fee already exists with a different `amount` or `due_date`, that is a conflict error. Existing data is never overwritten. A new fee gets its balance row (`amount_paid` 0) in the same step.
4. Each payment is resolved to a fee by (property `code`, unit `label`, `year`). An unknown fee is an error.
5. Each payment goes through the same rules as a manually entered payment (4.3), including no overpayment against the running balance and no future dates. The fee's balance row is locked and updated as each payment is added (4.3), so an import and a manual payment can't overpay the same fee together. Payments from a manual upload get the uploading user as `created_by`. Payments from the startup seed have no user.
6. **Duplicate payments are skipped.** A payment already exists when the same fee has one with the same `amount`, `received_on`, `method` and `reference`. This makes re-uploading safe. Known trade-off: two genuinely identical payments in one file look like a duplicate, so the second is skipped.
7. Amounts are parsed from strings straight into `Decimal`.

**How problems are reported.** Format problems (wrong types, bad dates or amounts, an unknown payment method) are reported first, for the whole file at once. Once those are fixed, problems that depend on the data (an unknown fee, an overpayment, a fee that conflicts with an existing one) are reported, again all at once. In both cases nothing is saved.

Result: counts (`properties_created`, `units_created`, `fees_created`, `payments_created`, `payments_skipped`). The command prints them. The endpoint returns them.

Upload safety: the size cap (1 MB) is checked explicitly before parsing, content must be valid JSON, and only the known fields are read.

### 4.5 Sign-in and users (`rest_framework.authtoken`)

- **Token auth.** Tokens work across origins, which suits a Vercel frontend with a separately hosted backend. Cookie sessions would need `SameSite=None`, CSRF handling and credentialed CORS. JWT would need a new package. Because only token auth is used, CSRF protection isn't needed for the API.
- **Users** are Django's built-in `User`. No roles: any signed-in user can do everything.
- **Default permission is `IsAuthenticated`.** Only login and the health check are public. A missing or invalid token returns `401`.
- **Endpoints:**
  - `POST /api/auth/login/` with `{ "username", "password" }`. `200` returns `{ "token", "username" }`. Wrong credentials return `400` (standard error, see 5.0).
  - `POST /api/auth/logout/` deletes the caller's token. `204`.
  - `GET /api/auth/me/` returns `{ "id", "username" }`.
- **Login rate limit:** DRF's built-in scoped throttle, 10 requests per minute per client, returning `429`. The throttle cache lives in each server process, so with several workers the limit is approximate. That is enough for a demo, and the production plan covers a shared cache.
- **Demo users:** `python manage.py seed_demo_users` creates `user1` and `user2` if they don't exist (idempotent). The password comes from `DEMO_STAFF_PASSWORD`. If the variable isn't set, the command creates nothing. Locally `.env.example` has a documented default. A deployed instance uses its own password, shared privately with the reviewers.
- **Showing it works for other users:** sign in as `user1`, record a payment, sign out, sign in as `user2` and record another. The payment history shows who entered each one.
- **Known trade-offs:** DRF tokens don't expire, and the frontend keeps the token in `localStorage`, which is exposed if the site has an XSS bug. Production would use short-lived tokens or httpOnly cookies ([DESIGN.md](../DESIGN.md)).

### 4.6 Dates and time (the safe way)

Two different kinds of values, handled differently:

| Kind | Examples | Storage | Time zone involved? |
|---|---|---|---|
| Business date | `due_date`, `received_on` | `DateField` (plain `YYYY-MM-DD`) | No. A due date means the same calendar day for everyone. |
| Moment in time | `created_at` | timestamp with time zone, stored in UTC | Yes, converted only for display |

Rules:

- `USE_TZ = True`. Naive datetimes are never used.
- `TIME_ZONE` is the Housing Office's own time zone, set from `REGISTRY_TIME_ZONE` (an IANA name). The default is **`America/New_York`**, because the office is assumed to be US-based. It is one constant in `settings.py`, and changing it means changing one environment variable. **Business logic never names a time zone.** It only calls `current_date()`, which uses whatever the setting says. Clock changes (daylight saving) are handled by the time zone database, not by our code. **Confirm the office's real time zone before production**, because "overdue" flips at local midnight.
- **"Today" comes from one function, `current_date()`** in `services/balances.py`. It returns `timezone.localdate()`. Nothing else may call `date.today()`, `datetime.now()` or `datetime.utcnow()`. Overdue, "not in the future", and any other date comparison all use it.
- `REGISTRY_TODAY` (a fixed date) overrides `current_date()` for tests and demos. The app **refuses to start** if it is set while `DJANGO_DEBUG` is off (see 6.1), so a forgotten variable can't freeze statuses in production.
- API format: dates are `YYYY-MM-DD`. Timestamps are ISO 8601 in UTC with a `Z`.
- The frontend never turns a `YYYY-MM-DD` string into a JavaScript `Date`, because that reads it as UTC and can show the previous day ([FRONTEND.md](FRONTEND.md)).
- The "payment not in the future" rule is server-only, because it depends on the office's time zone, not the browser's.

### 4.7 Fee balance table (fast balances, no N+1)

**Why.** Adding up the payments ledger on every request gets slower as payments grow. Doing it one object at a time is worse (the N+1 problem: one extra query per property, unit or fee, so thousands of queries for a real city). So each fee's running total lives in its own table, and screens read that instead.

**The table.** `FeeBalance` has one row per fee: `fee` (one-to-one), `amount_paid`, `updated_at`. The payments table stays the ledger and the source of truth. The balance table is a running total of it.

**Who keeps it updated.** The payment service, inside the same transaction as the payment insert (4.3). The import does the same for each payment it adds (4.4). A fee and its balance row are created together. If a payment is rolled back, its balance change is rolled back with it.

**Why application code and not a database trigger.**

- Payments can only be created through the service (they are append-only and there is no admin), so there is one write path.
- A trigger would also catch SQL run outside the app, but it needs raw SQL in migrations, is harder to read and test, and hides logic from Python developers.
- Safety net: `python manage.py rebuild_balances` recalculates every balance from the ledger and reports differences, and a test checks that the table matches the ledger.
- If another system ever writes payments, add a trigger then (production plan in [DESIGN.md](../DESIGN.md)).

**What is still calculated.** `balance = amount − amount_paid`. Status is derived from the balance and `current_date()`, because overdue changes with the date.

**Queries.**

- **List:** one query over fees joined to their balances, grouped by property: distinct unit count, total balance, and overdue balance (the shared overdue filter from 4.2). The payments table isn't touched. Fee and balance are one-to-one, so no rows are duplicated and the sums are correct.
- **Detail:** properties, units, and fees with `select_related("balance")`, plus one prefetch of payments for the history (newest first, with `select_related("created_by")` so usernames arrive in the same query). A fixed handful of queries.
- **Rule:** serializers never run queries of their own.
- **Proof:** a test asserts the exact query count for list and detail, and that it stays the same after more properties are added.

### 4.8 Adding a property or a unit (`services/registration.py`)

Staff add properties and units from the UI. They only enter an address and unit labels. The server does the rest.

**New property** (`POST /api/properties/`)

1. Check the input: the address is required (at most 200 characters) and not already used (compared ignoring case). `units` must be a list with at least one label. Each label is required, at most 20 characters, and not repeated in the list (compared ignoring case). Every problem is reported at once, keyed `address`, `units`, or `units[1]` for a label.
2. Work out the **fee schedule** (below): the fees still ahead.
3. In one transaction, create the property with the next free code in the sequence `P1`, `P2`, `P3`... (the form doesn't ask for a code), then each unit, then each unit's fees and balance rows. If another request took the same code at that moment, retry with a fresh code (up to 3 times). If anything fails nothing is saved.

**New unit** (`POST /api/properties/{id}/units/`): the label is required, at most 20 characters, and not already in that property (compared ignoring case). The unit and its fees are created in one transaction. The same label in a different property is fine.

**The fee schedule.** A new unit is charged the annual fees that are **still ahead**. For each fee year the registry charges, the **usual** fee is the amount and due date shared by the most fees of that year (one odd fee doesn't change it). A unit gets that fee only if its due date is today or later, in the office time zone. **Fees already due before the unit was added are not charged**, so a new property never starts with an overdue balance it could not have paid. For example, on 2 Dec 2026 a new unit gets the 2027 fee (250.00 and 262.00 are the usual 2026 and 2027 amounts) but not the 2026 fee that fell due on 1 July 2026. A fee due today is still ahead (it is overdue only from the day after). Each new fee starts with a balance row at zero paid. When no year is still ahead, or the registry has no fees at all, the unit starts with no fees.

**Logging.** `registry` process, events `property_added` and `unit_added`, with the ids and how many units and fees were created.

## 5. API

Base path `/api/`. JSON, except the upload. Money is returned as strings with two decimals (`"250.00"`). Dates are `YYYY-MM-DD`. Timestamps are ISO 8601 UTC. Every endpoint except `POST /api/auth/login/` and `GET /api/health/` requires `Authorization: Token <token>`. No pagination in the first version.

### 5.0 Response conventions (the same for every endpoint)

**Success**

| Case | Status | Body |
|---|---|---|
| Read one thing | `200` | The object itself |
| Read a list | `200` | `{ "count": 3, "results": [ ... ] }` (the shape pagination would use later, so adding it won't break the frontend) |
| Create | `201` | The created object |
| Nothing to return (logout) | `204` | Empty |

**Errors: one shape, always**

```json
{
  "error": {
    "code": "validation_error",
    "message": "Please correct the highlighted fields.",
    "request_id": "req_8f3a2c1d9b7e",
    "fields": { "amount": ["Payment of 300.00 is more than the remaining balance of 250.00."] }
  }
}
```

- `code` is a stable machine-readable string. `message` is a short sentence for people. `request_id` identifies the request in the logs (see 6.2) and is also sent in an `X-Request-ID` header on every response, success or error, so support can find the exact request. `fields` appears only for validation errors, keyed by field name (or by location for imports, e.g. `payments[3].amount`). Values are lists of messages. A problem about the whole form uses the key `non_field_errors`, and a file problem uses `file`.

| Status | `code` | When |
|---|---|---|
| `400` | `validation_error` | Bad input, including wrong login credentials and any import problem |
| `401` | `not_authenticated` | Missing or invalid token |
| `403` | `permission_denied` | Reserved (no roles yet) |
| `404` | `not_found` | Unknown fee or property |
| `405` | `method_not_allowed` | Wrong HTTP method |
| `413` | `payload_too_large` | Upload over 1 MB |
| `429` | `throttled` | Too many login attempts |
| `500` | `server_error` | Unexpected failure. The message is generic. Details are logged, never returned. |
| `503` | `service_unavailable` | Health check could not reach the database |

One DRF exception handler (`registry/exceptions.py`) builds every error response, so even framework errors (401, 404, 405, 429) have this shape. Services raise `ServiceValidationError` and never build responses.

**Why this shape.** It follows the common payment-API pattern, as in [Stripe's error object](https://docs.stripe.com/api/errors): one `error` object with a machine `code`, a human `message`, the field in error, and a request id for support. Keys are snake_case and missing values are left out, like a plain Python dict. The formal IETF standard, [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) (`application/problem+json`, with `type`, `title`, `status`, `detail`), is a close cousin. We didn't pick it because its URI-based `type` and extra members add ceremony without helping a single internal frontend. Money stays a two-decimal string, as in the seed file and as PayPal does, rather than integer cents as Stripe does.

### 5.1 `GET /api/properties/`

Optional query: `?search=oak` filters by address (case-insensitive, contains).

```json
{
  "count": 3,
  "results": [
    {
      "id": 1,
      "code": "P1",
      "address": "120 Oak Street",
      "unit_count": 4,
      "outstanding_balance": "936.00",
      "overdue_balance": "250.00",
      "status": "overdue"
    }
  ]
}
```

### 5.2 `GET /api/properties/{id}/`

```json
{
  "id": 1,
  "code": "P1",
  "address": "120 Oak Street",
  "outstanding_balance": "936.00",
  "status": "overdue",
  "as_of": "2026-11-20",
  "units": [
    {
      "id": 1,
      "label": "1A",
      "outstanding_balance": "0.00",
      "status": "paid",
      "fees": [
        {
          "id": 10,
          "year": 2026,
          "amount": "250.00",
          "due_date": "2026-07-01",
          "amount_paid": "250.00",
          "balance": "0.00",
          "status": "paid",
          "payments": [
            {
              "id": 1,
              "amount": "250.00",
              "received_on": "2026-03-02",
              "method": "check",
              "reference": "1043",
              "created_at": "2026-12-02T14:05:00Z",
              "created_by": null
            }
          ]
        }
      ]
    }
  ]
}
```

`status` of a fee is one of `paid`, `partly_paid`, `unpaid`, `overdue`.

Units and properties use the **same four status words as fees**: `paid`, `partly_paid`, `unpaid`, `overdue`. A property's `status` is worked out from its totals: `overdue` when anything is overdue, otherwise `paid` when nothing is owed, otherwise `partly_paid` when something has been paid and something is still owed, otherwise `unpaid`. It is `null` when the property has no fees. The list and the property screen use the same rule, and the status changes as soon as a payment is saved or the calendar passes a due date.

`as_of` is today's date in the office time zone (4.6). The frontend uses it to prefill and limit the date of a payment, instead of the browser's date. Each unit has `outstanding_balance` (what is owed on all its fees) and a `status` worked out the same way from its fees: `overdue` when any fee is overdue, `paid` when nothing is owed, `partly_paid` when something has been paid and something is still owed (for example one year paid and the next not yet), and `unpaid` when nothing has been paid. A unit with no fees has `status: null`, and the screen shows no pill for it. The server works these out, so the frontend never adds up money.

Each fee includes its `payments` (the payment history), newest `received_on` first. `created_by` is the username of whoever entered it, or `null` for payments loaded by the startup seed. The history comes with the detail response, so the UI needs no request per fee.

### 5.3 `POST /api/fees/{fee_id}/payments/`

Request:

```json
{ "amount": "50.00", "received_on": "2026-11-20", "method": "check", "reference": "1050" }
```

- `201`: the saved payment (with `created_by` as the username) and the fee's updated totals:

```json
{
  "id": 16,
  "amount": "50.00",
  "received_on": "2026-11-20",
  "method": "check",
  "reference": "1050",
  "created_at": "2026-12-02T14:05:00Z",
  "created_by": "user1",
  "fee": { "id": 10, "amount_paid": "88.00", "balance": "174.00", "status": "partly_paid" }
}
```

  The current frontend refetches the property detail after a save, so it only needs the `201`. The fee totals are there for any client that doesn't want a second request.
- `400`: the standard error with `fields` (for example `amount`).
- `404`: the fee doesn't exist.
- Double submit: the UI disables Save while the request is in flight. Payment APIs such as Stripe also accept an `Idempotency-Key` header so a retried request can't record a second payment. That is left to the production plan ([DESIGN.md](../DESIGN.md)).

### 5.4 `POST /api/import/`

`multipart/form-data` with one field, `file`, in the seed format.

- `200`: the import summary.

```json
{
  "properties_created": 0,
  "units_created": 0,
  "fees_created": 0,
  "payments_created": 2,
  "payments_skipped": 15
}
```

- `400`: nothing was saved. The standard error, with every problem listed in `fields` by location:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The file has 2 problems. Nothing was imported.",
    "fields": {
      "payments[3].amount": ["Payment of 300.00 is more than the remaining balance of 250.00."],
      "payments[7]": ["No fee found for property P9, unit 1A, year 2026."]
    }
  }
}
```

- `413`: the file is larger than the size cap.

### 5.5 Auth endpoints

See 4.5. Responses follow the same conventions: `POST /api/auth/login/` returns `200 { "token", "username" }`, `POST /api/auth/logout/` returns `204`, and `GET /api/auth/me/` returns `200 { "id", "username" }`.

### 5.6 `GET /api/health/`

Public, not rate limited, and exempt from the HTTPS redirect (so the hosting platform's health check isn't redirected). It runs a trivial database query.

- `200 { "status": "ok" }` when the app and the database respond.
- `503` with the standard error (`service_unavailable`) when the database can't be reached.
- It returns no version, settings or other internals.

### 5.7 Payment history

No separate endpoint. History is part of the property detail response (5.2).

### 5.8 `POST /api/properties/`

Adds a property with its units (4.8).

```json
{ "address": "9 New Road", "units": ["1A", "1B"] }
```

- `201`: the new row of the properties list (`id`, `code`, `address`, `unit_count`, `outstanding_balance`, `overdue_balance`).
- `400`: the standard error. `fields` is keyed `address`, `units` or `units[1]`, for example `{ "address": ["A property with this address already exists."] }`.

### 5.9 `POST /api/properties/{id}/units/`

Adds one unit, with its fees, to a property (4.8).

```json
{ "label": "3A" }
```

- `201`: `{ "id": 21, "label": "3A", "fees_created": 1 }`.
- `400`: the standard error with `fields.label`, for example `{ "label": ["Unit 3A already exists in this property."] }`.
- `404`: the property doesn't exist.

## 6. Configuration and startup

All settings come from environment variables (no secrets in code). The full table is in [DESIGN.md](../DESIGN.md). Backend-specific points:

- `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` (**defaults to false**, so forgetting it fails safe), `DJANGO_ALLOWED_HOSTS`
- Database: `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_SSLMODE` (separate variables, no extra package; set `require` for a hosted database)
- `CORS_ALLOWED_ORIGINS`: `http://localhost:54173` locally with Docker Compose, only the Vercel origin in production, no wildcard. Cookies and credentials are not used. The `X-Request-ID` response header is exposed (`CORS_EXPOSE_HEADERS`) so browser code can read it.
- `REGISTRY_TIME_ZONE`: the office's IANA time zone (default `America/New_York`, assumed until the office confirms its own)
- `REGISTRY_TODAY`: optional fixed date for tests and demos. A separate override from the time zone, and not allowed in production.
- `DEMO_STAFF_PASSWORD`: password for the seeded demo users (`user1`, `user2`)
- `SEED_FILE_PATH`: where `seed_registry` reads the registry file (default `seed/registry.json` next to `backend/`)
- `PORT`: set by the host. The server binds to it (default 8000).
- `LOG_LEVEL`: default `INFO`. Logs go to stdout. Tokens, passwords and request bodies are never logged.

### 6.1 Startup checks (run before anything else)

Safety checks run first, before waiting for the database, migrating or seeding, so a bad configuration stops the deploy early with a clear message instead of failing halfway.

When `DJANGO_DEBUG` is off, `registry/checks.py` (registered as Django system checks) raises an error if any of these is true. "Off" is decided once from the environment as the `PRODUCTION_MODE` setting, not read from Django's `DEBUG` at run time, because Django's test runner switches `DEBUG` off while tests run:

- `DJANGO_SECRET_KEY` is missing, too short (under 50 characters) or still the development placeholder
- `DJANGO_ALLOWED_HOSTS` is empty
- `CORS_ALLOWED_ORIGINS` is empty or contains `*`
- `REGISTRY_TODAY` is set
- `DEMO_STAFF_PASSWORD` is still the local default from `.env.example`

Whatever `DJANGO_DEBUG` is, an invalid `REGISTRY_TIME_ZONE` (not a real IANA name) stops startup: Django refuses it while loading settings ("Incorrect timezone setting"). A `REGISTRY_TODAY` that is not a `YYYY-MM-DD` date is also an error. The startup log line shows the zone in use.

Production security settings are set so that `python manage.py check --deploy` reports no warnings: `SECURE_PROXY_SSL_HEADER` (the host terminates HTTPS), `SECURE_SSL_REDIRECT` with the health path exempt, HSTS, secure cookie flags, and `X_FRAME_OPTIONS`.

Startup order in `entrypoint.sh`:

1. `manage.py check` (and `check --deploy` when `DJANGO_DEBUG` is off). Stop on any error.
2. Wait for the database.
3. `migrate`
4. `seed_registry` and `seed_demo_users` (both idempotent, so restarts are safe)
5. Start `gunicorn` on `$PORT`.

CI runs the same two checks with a production-like environment.

### 6.2 Logging

One simple format everywhere, readable by a person and easy to grep or parse. It uses Python's built-in `logging`, so no package. Logs go to stdout, where Docker and Render collect them.

**Format.** One line per event, `key=value` pairs, lowercase snake_case keys, values with spaces in double quotes:

```
time=2026-12-02T14:05:00Z level=INFO process=payment event=recorded request_id=req_8f3a2c1d9b7e user=user1 fee_id=10 amount=50.00 balance=212.00
```

**Base fields, on every line, in this order**

| Field | Meaning |
|---|---|
| `time` | UTC, ISO 8601 with `Z` |
| `level` | `INFO` normal, `WARNING` rejected or suspicious, `ERROR` unexpected or failed |
| `process` | Which part of the app, from the fixed list below |
| `event` | What happened, a short fixed word such as `recorded` or `rejected` |
| `request_id` | The id from the API response (`req_...`), or `-` outside a request (commands) |
| `user` | Username of the signed-in user, or `-` |

After these come the extra fields for that process. Lines written by libraries (Django, gunicorn) use `process=system` with a `message` field. A successful health check is not logged at all, neither as a `health` line nor as a `request` line.

**Processes and events**

| `process` | `event` values | Extra fields |
|---|---|---|
| `startup` | `check_passed`, `check_failed`, `migrated`, `seeded`, `server_started` | `step`, `reason`, `time_zone`, counts |
| `request` | `completed` (one line for every request) | `method`, `path`, `status`, `duration_ms` |
| `auth` | `login_succeeded`, `login_failed`, `logout`, `throttled` | `username`, `reason` |
| `payment` | `recorded`, `rejected` | `fee_id`, `amount`, `method`, `balance`, `reason` (the fields in error) |
| `import` | `started`, `finished`, `failed` | `source` (`seed` or `upload`), counts, `problems` |
| `registry` | `property_added`, `unit_added` | `property_id`, `unit_id`, `code`, `units`, `fees` |
| `balance` | `rebuilt`, `drift_found` | `fees_checked`, `drift_count` |
| `health` | `failed` (a success is not logged, to avoid noise) | `reason` |
| `error` | `unhandled` | `exception` (class name), `path` |

Examples:

```
time=2026-12-02T14:04:10Z level=WARNING process=auth event=login_failed request_id=req_41c0d7a2e9b3 user=- username=user1 reason=wrong_credentials
time=2026-12-02T14:05:00Z level=WARNING process=payment event=rejected request_id=req_77aa10c4be52 user=user2 fee_id=10 amount=300.00 reason=amount
time=2026-12-02T14:07:30Z level=INFO process=import event=finished request_id=req_c95e2b08d1f4 user=user1 source=upload payments_created=2 payments_skipped=15
time=2026-12-02T14:07:30Z level=INFO process=request event=completed request_id=req_c95e2b08d1f4 user=user1 method=POST path=/api/import/ status=200 duration_ms=84
```

**How it works**

- `log_event(process, event, level, **fields)` in `logs.py` is the only way to write a log line, so every line has the same shape. Nobody formats a log string by hand.
- `middleware.py` creates a new request id for every request (it never trusts one sent by the client), stores it, and adds it to the `X-Request-ID` response header and to error bodies. Every log line written during the request gets the same `request_id` and `user` automatically.
- For an unexpected error, the `error` / `unhandled` line is followed by Python's normal traceback lines.

**How support uses it.** Ask the user for the `request_id` shown in the error (or the `X-Request-ID` header), then search the logs for `request_id=req_...` to see everything that happened in that request.

**Never logged:** passwords, tokens, request bodies, uploaded file contents, and payment references. Only ids and amounts are logged for payments.

**Level.** `LOG_LEVEL` sets the minimum level (default `INFO`).

## 7. Deployment readiness (Render)

Facts checked against Render's docs ([free tier](https://render.com/docs/free), [Blueprint reference](https://render.com/docs/blueprint-spec), [health checks](https://render.com/docs/health-checks)):

- A free web service spins down after 15 minutes without traffic, and the next request takes about a minute to wake it.
- A free Render Postgres expires after 30 days and has no backups.

What this means for the design:

- **Database:** use a managed Postgres that doesn't expire in 30 days (Neon's free tier is the choice to check at deploy time), in the same region as the backend. The review call may happen after 30 days, so an expiring database is a real risk. Connection uses the `POSTGRES_*` variables with `POSTGRES_SSLMODE=require`.
- **Cold start:** startup runs checks, migrate and seed before serving. All are quick and idempotent. The README tells reviewers the first request may take about a minute.
- **Blueprint:** a `render.yaml` at the repo root describes the web service: Docker runtime, `backend/Dockerfile`, `healthCheckPath: /api/health/`, and environment variables. Secrets are marked as set in the dashboard, not stored in the file. Verify field names against the Blueprint reference when writing it.
- **Migrations run in `entrypoint.sh`**, not in a Render pre-deploy step, because pre-deploy commands could not be confirmed for the free plan. This also keeps Docker Compose and Render identical.
- **Dockerfile:** slim Python image, dependencies pinned, non-root user, `PYTHONUNBUFFERED=1`, binds to `$PORT`. It is built from the repository root (`docker build -f backend/Dockerfile .`), so it can copy the seed file into the image.
- Deploy order and the runbook are in [DESIGN.md](../DESIGN.md).

## 8. Tests (required by the brief)

Django test runner against PostgreSQL. No tests are added beyond what the exam asks for and the rules above.

| Area | Cases |
|---|---|
| Balance math | Sum of split payments equals the fee exactly (30.04 + 70.07 + 149.89 = 250.00, status `paid`). Balance for partial and no payments. |
| Status | `paid`, `partly_paid`, `unpaid`, `overdue`. Overdue beats partly paid. Not overdue on the due date, overdue the day after. Uses `REGISTRY_TODAY`. |
| Dates and time | "Today" follows `REGISTRY_TIME_ZONE`, including just before and after local midnight and across a daylight-saving change. Changing the setting to another zone changes the result with no code change. An invalid zone name stops startup. A payment dated tomorrow (office time) is rejected. |
| Property totals | `outstanding_balance` and `overdue_balance` for the seed data (936.00, 780.00, 1036.00). |
| Payment rules | Zero or negative amount, more than 2 decimals, overpayment, future date, bad method, missing fields, overlong reference. Valid payment with and without a reference. |
| Response format | Every error case returns `{ "error": { "code", "message", "request_id" } }`, validation errors include `fields`, and every response has an `X-Request-ID` header. Covers `400`, `401`, `404`, `405`, `413`. Lists return `{ count, results }`. |
| Query count | Exact query count for the list and detail endpoints, unchanged after adding more properties. |
| Balance table | `amount_paid` equals the ledger sum after the seed load, after a payment, after an import, and after a rejected (rolled back) payment. `rebuild_balances` repairs a deliberately corrupted row. |
| Auth | Login returns a token. Wrong password is rejected. Every other endpoint returns `401` without a token. `created_by` is set from the signed-in user and a `created_by` in the request body is ignored. Two different users can each record a payment. Login is throttled after the limit. |
| Health | `200` with no token. `503` when the database is unavailable. |
| Startup checks | Each unsafe production setting in 6.1 makes `manage.py check` fail. |
| Logging | A payment, a failed login and an import each write one line in the 6.2 format with the same `request_id` as the response header. Passwords and tokens never appear in the log output. |
| Search | `?search=` matches addresses case-insensitively. |
| Add property and unit | A new property gets the next code, its units and only the usual fees still ahead (on the pinned date that is 2027 at 262.00, due 1 July 2027; the 2026 fee is not charged), with zero paid and nothing overdue. Bad input gets a message per field and saves nothing. A used address (any case), a repeated or too long label, and an empty units list are refused. A new unit is refused when its label exists in that property (any case). The usual fee ignores one odd fee. A fee due today is charged and one due yesterday is not. An empty registry gives no fees. Unit totals and statuses and `as_of` appear in the detail. |
| Import | Seed loads to the expected counts. Second run creates nothing new. A bad row saves nothing (atomic). Conflicting fee amount is rejected. |

## 9. Improvements after the first build

Changes made after the first version of the code was generated, based on feedback from using it. The sections above describe the first build. This section says where it changed.

### 9.1 Staff configure the fees when adding a property or a unit

**Why.** The first build chose the fees itself (section 4.8): only the usual fees still ahead. That is the right default, but staff had no way to register a late property that really owes 2026, or to charge a different amount.

**What changed.** `POST /api/properties/` and `POST /api/properties/{id}/units/` accept an optional `fees` list:

```json
{ "address": "9 New Road", "units": ["1A", "1B"], "fees": [{ "year": 2027, "amount": "1500.00", "due_date": "2027-07-01" }] }
```

- **`fees` missing:** the default from 4.8 applies (the usual fees still ahead). Existing callers behave as before.
- **`fees` present:** exactly those rows are created, for **every** unit of a new property, or for the one new unit. `"fees": []` means no fees.
- **Past due dates are allowed** when staff type them. A fee whose due date has passed starts as **overdue**, so its full amount counts in the outstanding balance and in the overdue balance. The form warns about this before saving. The automatic default still never adds past fees.
- **Validation** (same helpers as payments and the import): year is a whole number from 1900 to 2200, amount is above zero with at most 2 decimals, due date is a valid `YYYY-MM-DD`, and a year can't appear twice. Errors are keyed `fees[0].year`, `fees[0].amount` and `fees[0].due_date`, and they are all reported at once with the label and address errors.
- **No new tables.** Each fee uses the existing `fees` table, with its zero `fee_balances` row. It is one transaction, so a failure saves nothing.

**New endpoint: `GET /api/fee-schedule/`.** Returns `{ "count": 1, "as_of": "2026-12-02", "results": [{ "year": 2027, "amount": "262.00", "due_date": "2027-07-01" }] }`, the fees a new unit gets by default (years still ahead) and today's office date. The add forms use it to pre-fill their fee rows and to warn about past dates.

**Tests:** `tests/test_registration.py` covers configured fees for a new property and a new unit (applied to every unit, several years, a past due date starting overdue, an empty list, bad rows reported together with nothing saved, the default when `fees` is missing) and the `fee-schedule` endpoint. `tests/test_api.py` checks that the endpoint needs a token.

### 9.2 Threaded server workers

**Found when:** a health check opened in a browser kept loading, and the log showed `WORKER TIMEOUT`.

**Cause:** the first build ran gunicorn with its default "sync" workers (2 of them). A sync worker serves one connection at a time, and browsers open spare idle connections. Two idle connections were enough to block every request until the worker timeout killed a worker. The same weakness applied on Render.

**Change:** `gunicorn.conf.py` now uses `gthread` workers with 8 threads each (`WEB_THREADS`, and `WEB_CONCURRENCY` for the worker count). An idle connection now holds only one thread. With 6 idle connections open the health check answers in under 0.1 s, and no worker timeouts appear in the log.

### 9.3 Deployment outcome

The deployment notes in section 7 were written before deploying. The result: the backend runs on Render from `render.yaml`, and the database is on Neon's free tier (direct host, `POSTGRES_SSLMODE=require`), which does not expire. Neon is the confirmed choice that section 7 left open.
