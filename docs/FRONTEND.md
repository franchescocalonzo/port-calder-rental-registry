# FRONTEND.md: Frontend design

Part of the design set. Overview: [DESIGN.md](../DESIGN.md). The API it calls: [BACKEND.md](BACKEND.md). Why it exists: [BUSINESS.md](BUSINESS.md).

## 1. Stack

React, TypeScript, Vite, Tailwind CSS, React Router, and the native `fetch` API, plus (approved, see [DESIGN.md](../DESIGN.md)):

- **Zod** for form validation schemas.

The look follows the shadcn design, written as plain Tailwind. We don't install shadcn, Radix or any component library. No state-management library and no HTTP client library. State is plain React hooks.

## 2. Structure

```
frontend/
├── package.json
├── vite.config.ts
├── vercel.json              # SPA rewrite so React Router deep links work
├── Dockerfile
└── src/
    ├── api/                 # fetch wrapper and typed endpoint functions
    ├── auth/                # token storage, sign-in state, route guard
    ├── pages/               # LoginPage, PropertiesPage, PropertyDetailPage, ImportPage, NotFoundPage
    ├── components/          # PaymentForm, StatusBadge, etc.
    │   └── ui/              # Small Tailwind building blocks in the shadcn style (Button, Input, Dialog, ...)
    ├── schemas/             # Zod schemas, one file per form (payment.ts, login.ts)
    ├── lib/                 # small helpers (money and date formatting, status labels, payment method options)
    ├── hooks/               # useResource (load data), useDebouncedValue (search), useDocumentTitle
    ├── types/               # Types matching the API responses
    └── main.tsx
```

## 3. Routes (React Router)

| Path | Page |
|---|---|
| `/login` | Sign-in (the only public page) |
| `/` | Properties list |
| `/properties/:id` | Property detail with units and fees |
| `/import` | Manual upload of a registry JSON file |
| `*` (anything else) | Page not found |

Every route except `/login` and the not-found page sits behind a route guard that redirects to `/login` when there is no token.

## 4. Screens (rough sketches)

### Properties list

```
+------------------------------------------------------------+
| Port Calder Rental Registry  [Import]  staff1  [Sign out]  |
+------------------------------------------------------------+
| Search by address [__________]                             |
+------------------------------------------------------------+
| Address                 | Units | Outstanding balance      |
| 120 Oak Street          |   4   | $936.00 (overdue $250.00)|
| 48 Harbor View Road     |   3   | $780.00                  |
| 7 Calder Mill Lane      |   4   | $1036.00                 |
+------------------------------------------------------------+
```

### Property detail

```
+------------------------------------------------------------+
| < Back   120 Oak Street      Outstanding: $936.00          |
| Show status [All v]                                        |
+------------------------------------------------------------+
| Unit 1B                                                    |
| Year | Amount | Due date   | Paid   | Balance | Status      |
| 2026 | 250.00 | 2026-07-01 | 250.00 |   0.00  | Paid        |
|   Payment history (3) [Show]                               |
|     2026-08-14  check #2210  149.89  entered by staff1     |
|     2026-06-20  card         70.07   entered by (seed)     |
| 2027 | 262.00 | 2027-07-01 |   0.00 | 262.00  | Unpaid [Record payment] |
+------------------------------------------------------------+
```

### Sign-in

```
  Username [______]
  Password [______]   <- error message shown here
  [Sign in]
```

### Record payment (dialog, opened per fee)

```
  Amount [______]     <- error message shown here
  Date received [____]
  Payment method [Select a method v]   <- error message shown here
                  (Check / Cash / Card)
  Reference (optional) [____]
  [Save payment] [Cancel]
```

### Import page

```
+------------------------------------------------------------+
| Import registry file                                       |
| Upload a JSON file in the same format as seed/registry.json|
|                                                            |
| Registry file [ Choose file ]  registry.json               |
| [Upload]                                                   |
|                                                            |
| Success: "Import finished. 2 payments added, 15 skipped."  |
| or Error list: payments[3].amount: message ...             |
+------------------------------------------------------------+
```

### Page not found

```
+------------------------------------------------------------+
| Port Calder Rental Registry                                |
+------------------------------------------------------------+
|                           404                              |
|                     Page not found                         |
|   The page you are looking for doesn't exist or was moved. |
|                                                            |
|                 [ Back to properties ]                     |
+------------------------------------------------------------+
```

## 5. Behavior

### API used by each screen

This is the contract between the frontend and [BACKEND.md](BACKEND.md). Every field the UI reads is listed.

| Screen or action | Request | What the UI uses |
|---|---|---|
| Sign-in | `POST /api/auth/login/` | `token`, `username` |
| Sign out | `POST /api/auth/logout/` | Nothing (`204`, empty body) |
| Properties list | `GET /api/properties/?search=` | `results[]`: `id`, `address`, `unit_count`, `outstanding_balance`, and `overdue_balance` (shown beside the balance when above zero) |
| Property detail | `GET /api/properties/{id}/` | `address`, `outstanding_balance`, `units[]` with `label`, `fees[]` (`id`, `year`, `amount`, `due_date`, `amount_paid`, `balance`, `status`, `payments[]`) |
| Record payment | `POST /api/fees/{fee_id}/payments/` | `201` means success, then the property detail is refetched. `400` gives `error.fields`. |
| Import | `POST /api/import/` | Summary counts on `200`. `error.fields` on `400`. |

### API access

- `src/api/` has one `request()` wrapper around `fetch`. It reads the base URL from `VITE_API_URL`, sends and parses JSON, and turns an error response (`error.fields`, see [BACKEND.md](BACKEND.md) 5.0) into a typed field-errors object. List responses arrive as `{ count, results }`.
- An empty body (`204`, such as sign-out) is handled and is not parsed as JSON.
- Every error has the same shape (`{ error: { code, message, request_id, fields? } }`). Errors with `fields` show next to the form fields. Any other error (`401`, `404`, `413`, `429`, `500`) shows `error.message` in a `role="alert"` message. For unexpected errors the message also shows the `request_id` as a "Reference" so a staff member can quote it to support.
- For file uploads the wrapper sends `FormData` and does not set `Content-Type`, so the browser adds the multipart boundary.
- Money values stay as strings from the API. The UI formats them for display and never does arithmetic on them.
- Dates stay as plain `YYYY-MM-DD` strings. Never pass them to `new Date()`, which reads them as UTC and can show the previous day in some time zones. Format them by splitting the string, or with `Intl.DateTimeFormat` using `timeZone: "UTC"`. Timestamps (`created_at`) are UTC and can be shown in the viewer's local time.

### Look and components (shadcn style, plain Tailwind)

- **Design tokens:** colors, radius and borders are CSS variables in `src/index.css`, using shadcn's token names (`--background`, `--foreground`, `--card`, `--muted`, `--muted-foreground`, `--border`, `--input`, `--primary`, `--destructive`, `--ring`, `--radius`). Tailwind reads them through its theme config. Changing the look means editing one place.
- **Style:** neutral palette, thin borders, rounded corners, subtle shadows, a visible focus ring on every interactive element, and a clean type scale.
- **Building blocks** in `src/components/ui/`: Button, Input, Label, Select, Dialog, Table, Badge, Card, Alert. Each is a small React component with a fixed set of Tailwind classes. No component library and no class-merging packages. **No table library either:** the tables are plain styled `<table>` elements, because the data is small and read-only (sorting, paging and column controls aren't needed).
- **Dialog:** built on the native HTML `<dialog>` element opened with `showModal()`. The browser traps focus, closes on Escape, and returns focus to the trigger, which supports the accessibility requirement without extra code or packages. The page state is updated on the dialog's `cancel` event (fired the moment Escape is pressed), not only on `close`, because the browser delivers `close` late and the dialog could not be reopened right away.
- **Select:** a native `<select>` styled with Tailwind, so it works well with the keyboard and on mobile.
- **Icons:** none needed. Where an icon helps, use inline SVG.
- The status `Badge` always contains the status text.

### Responsive layout (web and mobile)

- Mobile first, using Tailwind breakpoints. One column on phones.
- **Properties list:** a table from the `md` breakpoint up, stacked cards below it.
- **Property detail:** the fee table from `md` up. On phones each fee is a card of label and value pairs (year, amount, due date, paid, balance, status). Same data, same text status.
- **Payment dialog:** full width on phones, with touch targets of at least 44px. Inputs use mobile-friendly types (`type="date"`, `inputMode="decimal"` for amount).
- **Header:** the username and Sign out stay reachable on small screens. Links wrap instead of overflowing.
- No horizontal page scroll at 360px wide. Checked at 360px, 768px and 1280px.

### Validation schemas (Zod)

- One schema file per form in `src/schemas/` (`payment.ts`, `login.ts`). All client rules live there, and TypeScript types come from the schema with `z.infer`.
- Schemas check format only:
  - payment: amount is a positive number with at most 2 decimals, date is present and is a real calendar date (the "not in the future" rule is server-only, because it depends on the office's time zone, not the browser's), method is one of check, cash or card, reference is at most 50 characters
  - login: username and password are required
- On submit, the schema runs first. Its errors show next to the fields with no request sent. If it passes, the request goes to the server, and the server's field errors show in the same places.
- **The server stays the authority.** Rules that need data (overpayment against the balance, unknown fee, all import rules) exist only on the server. Shared constants (allowed methods, reference length) appear in both places and are noted in both.
- The import page only checks the file type (`.json`) and size (1 MB). The server validates the content.

### Sign-in

- `LoginPage` posts to `POST /api/auth/login/`. On success it stores the token and username and goes to `/`. On failure it shows `error.fields.non_field_errors` (wrong credentials) or `error.message` (for example when too many attempts are made).
- The token is kept in `localStorage` and sent by `request()` as `Authorization: Token <token>`. Known trade-off: it is exposed if the site has an XSS bug ([DESIGN.md](../DESIGN.md)).
- A `401` from any request clears the token and redirects to `/login`.
- The header shows the signed-in username and a "Sign out" button, which calls `POST /api/auth/logout/` and clears the token.
- Demo users and the password are documented in the README. A deployed instance shares its own password privately with the reviewers.

### Search and filter

- **Search properties by address:** a labeled search box on the list page sends `?search=` to the API (after a short pause while typing). Results update in place.
- **Filter units by status:** a labeled select on the property page (All, Paid, Partly paid, Unpaid, Overdue). It filters the already-loaded data in the browser, because status is computed by the server and returned with each fee. A unit shows if any of its fees match.

### Payment history

- Each fee has a "Payment history" toggle (a button with `aria-expanded`). It lists the fee's payments from the property detail response: date received, method, reference, amount, and who entered it (the username, or "seed" when none).
- After a new payment is saved, the refetched data includes it.

### Payment form

- Posts to `POST /api/fees/{id}/payments/`.
- **Payment method is a dropdown** (the native styled `<select>` with a visible "Payment method" label). The options are Check, Cash and Card, and they send the values `check`, `cash` and `card`. It starts on a "Select a method" placeholder with no default, so staff must choose on purpose. If it is left empty, the schema shows "Select a payment method" next to the field. The option list is one constant in `src/lib/`, shared by the form and the Zod schema.
- Validated first by the Zod payment schema, then by the server. Each field error, from either one, is shown next to its field.
- On success the form closes and the property data is refetched, so balances and statuses update.

### Import page

- A labeled file input (`accept=".json"`) and an Upload button. Sends the file to `POST /api/import/`.
- On success: shows the returned counts.
- On `400`: lists each entry of `error.fields` (the key is the location, such as `payments[3].amount`) in a `role="alert"` region, and says clearly that nothing was saved.
- After a successful import, the properties list is refetched on the next visit.

### Page not found

- A `*` route shows the not-found screen for any unknown URL. Because Vercel rewrites every path to `index.html`, a typed or old link reaches the app instead of a Vercel error page.
- The same screen is used when the property detail request returns `404 not_found` (with the message "Property not found").
- It has a real `<h1>`, sets the page title, and has one link, "Back to properties", that goes to `/` (which sends signed-out visitors to sign-in).
- It sits outside the route guard, so it shows the same thing whether or not the visitor is signed in.

### General

- Loading and error states are shown on every page.
- Statuses are shown as text. A small lookup in `src/lib/` maps the API value to the label: `paid` → "Paid", `partly_paid` → "Partly paid", `unpaid` → "Unpaid", `overdue` → "Overdue". The status filter uses the same API values.

## 6. Accessibility (required by the brief)

- Every input has a visible `<label>` tied with `htmlFor`/`id`, including the file input, the sign-in fields, the search box and the status filter.
- The sign-in error and the history toggle follow the same rules: errors in a `role="alert"` region, the toggle exposes `aria-expanded`.
- Everything works by keyboard. The payment dialog or panel moves focus to its first field on open, returns focus to the trigger on close, and closes with Escape.
- Status is always text. Color is extra emphasis only, never the only signal.
- Field errors are linked with `aria-describedby` and set `aria-invalid`. A region with `role="alert"` announces errors to screen readers.
- Tables use real `<table>`, `<th scope>` and `<caption>` markup.
- Tailwind color pairs are chosen for enough contrast.
- Checked in a browser: the payment dialog and the upload work from the keyboard (focus moves in, Escape closes and returns focus), and every validation message sits beside its field. Still to do: listen to the errors with a screen reader.

## 7. Configuration and deployment

- `VITE_API_URL`: backend base URL, set at build time. Local: `http://localhost:8000`. Production: set in the Vercel dashboard.
- Local dev origin is `http://localhost:5173`. The backend must allow it through CORS ([BACKEND.md](BACKEND.md)).
- **Vercel:** project root is `frontend/`. `vercel.json` rewrites every route to `index.html`.
- **Docker Compose:** the `frontend` service runs the Vite dev server on port 5173 ([DESIGN.md](../DESIGN.md)).
- CI runs the type check and the production build, which also guards the Vercel build.
