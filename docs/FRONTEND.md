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
    ├── components/          # UnitCard, PaymentDialog, AddPropertyDialog, AddUnitDialog, StatusBadge, ...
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

### Navigation (sidebar)

```
+----------------+
| [logo] Port Calder        <- the logo and the name link to Properties
|        Rental Registry
|
| [home]   Properties       <- the current page is highlighted
| [upload] Import
|
|
| ---------------
| [user]   user1            <- who is signed in
| [exit]   Sign out
+----------------+
```

- On large screens it is a fixed sidebar on the left. The current page is highlighted and marked with `aria-current="page"`. **Properties stays highlighted on a property's own screen**, since that is part of Properties.
- On a phone it becomes a slim top bar (logo and name, and a menu button). The button (`aria-expanded`) opens the same links, the user and Sign out. The menu closes when you go to another page.
- Every item has an icon (logo, home, upload, user, log out, menu). The icons are decorative, and the words carry the meaning. The user line is read as "Signed in as user1".

### Main screen (properties)

```
+------------------------------------------------------------+
| Rental Registry                              [ Properties ]|
| (search) Search property address...        (+) Add property|
| PROPERTY                              UNITS . OUTSTANDING  |
|------------------------------------------------------------|
| 120 Oak Street                              $936.00      > |
| 4 units                                     Outstanding    |
|                                             Overdue $250.00|
| 48 Harbor View Road                         $780.00      > |
| ...                                                        |
+------------------------------------------------------------+
```

Each row is a link to the property. The small "Overdue" line is shown only when something is overdue.

### Property details (one panel per unit)

```
PROPERTY / BACK TO PROPERTIES
120 Oak Street                              [Overdue $936.00]
4 registered units
+------------------------------------------------------------+
| Units                                                 (+)  |
| [All statuses v]                                  4 units  |
|------------------------------------------------------------|
| Unit 1A                                          [Paid]    |
| Year coverage: 2026-2027                                   |
| 2 annual fees . Total outstanding                          |
| $0.00                                                      |
|------------------------------------------------------------|
| Annual fee breakdown                                       |
| Year  Due date     Fee    Paid   Balance  Status           |
| 2026  Jul 1, 2026  $250   $250   $0       [Paid]           |
| 2027  Jul 1, 2027  $262   $262   $0       [Paid]           |
|                              View payment history  v       |
|------------------------------------------------------------|
| Payment history                            [2 payments]    |
| Date          Year  Method           Amount                |
| Mar 2, 2026   2026  Check  Ref. 1043  $250                 |
| Nov 2, 2026   2027  Check  Ref. 1187  $262                 |
| Each payment belongs to its corresponding annual fee.      |
+------------------------------------------------------------+
```

- The pill at the top right shows the **property's** status with what it owes, in the same four words as fees: Paid, Partly paid, Unpaid or Overdue (for example "Partly paid $686.00"). It comes from the server's `status` and updates after every payment. It is hidden when the property has no fees.
- The unit header is a button. Clicking it opens that unit's panel. **One unit is open at a time**: opening another closes the first.
- The header shows the unit name, one status pill (Paid, Partly paid, Unpaid or Overdue, the same words as a fee; no pill when the unit has no fees), **Year coverage** (the first and last fee year, such as 2026-2027), the fee count, and the total outstanding.
- The fee table has one row per year, with the **due date** and the **status** as their own columns. Under a year that still owes, a **Record payment +** button opens the payment modal. On a phone the due date and status sit under the year, so the table fits.
- **View payment history** opens the payment table under the fee table, and the same button then reads "Hide payment history". All the unit's payments are in one list, oldest first, with the year of the fee each belongs to.
- Money without cents shows as "$250"; amounts with cents keep them ("$149.89"), so nothing is rounded. Headline totals always show cents ("$262.00").

### Record payment (modal, opened from a fee)

```
Record payment                                            [x]
+--------------------------------------------------------+
| Unit 1B . 2027 Fee                                     |
| Remaining balance                              $262.00 |
+--------------------------------------------------------+
Payment amount        $ [______] [Full amount]   <- error message shown here
Date received         [Dec 2, 2026]   (prefilled with the office's today)
Payment method        [Select a method v]   <- error message shown here
Reference (optional)  [Enter reference]
                                   [Cancel] [Save payment]
```

### Add property (modal)

```
Add property                                              [x]
Property address      [Enter property address]
Units                 Add one or more units     [+ Add unit]
  [ 1A ]  (trash)
  [ 1B ]  (trash)
                                [Cancel] [Create property]
```

### Add unit (modal, from the (+) beside "Units")

```
Add unit                                                  [x]
Unit label   [______]      For example 1A or 101.
                                      [Cancel] [Add unit]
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
| Property detail | `GET /api/properties/{id}/` | `address`, `outstanding_balance`, `as_of` (the office's today), `units[]` with `label`, `outstanding_balance`, `status` and `fees[]` (`id`, `year`, `amount`, `due_date`, `amount_paid`, `balance`, `status`, `payments[]`) |
| Add property | `POST /api/properties/` | `201` returns the new list row (its `id` opens the property screen). `400` gives `error.fields` such as `address` and `units[1]`. |
| Add unit | `POST /api/properties/{id}/units/` | `201` returns `{ id, label, fees_created }`. `400` gives `error.fields.label`. |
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

- **Design tokens:** colors, radius and borders are CSS variables in `src/index.css`, using shadcn's token names (`--background`, `--foreground`, `--card`, `--muted`, `--muted-foreground`, `--border`, `--input`, `--primary`, `--destructive`, `--ring`, `--radius`, plus `--success`, `--warning` and `--info` for status pills). Tailwind reads them through its theme config. Changing the look means editing one place.
- **Style:** neutral palette, thin borders, rounded corners, subtle shadows, a visible focus ring on every interactive element, and a clean type scale.
- **Building blocks** in `src/components/ui/`: Button, Input, Select, Field (label, hint and error), Dialog, Card, Alert and the icons. Each is a small React component with a fixed set of Tailwind classes. No component library and no class-merging packages. **No table library either:** there are no data tables. Properties are rows and fees are cards, which also read well on a phone.
- **Dialog:** built on the native HTML `<dialog>` element opened with `showModal()`. The browser traps focus, closes on Escape, and returns focus to the trigger, which supports the accessibility requirement without extra code or packages. The page state is updated on the dialog's `cancel` event (fired the moment Escape is pressed), not only on `close`, because the browser delivers `close` late and the dialog could not be reopened right away.
- **Select:** a native `<select>` styled with Tailwind, so it works well with the keyboard and on mobile.
- **Icons:** small inline SVGs in `ui/icons.tsx` (logo, home, upload, user, log out, menu, search, plus, chevrons, trash, close). They are decorative (`aria-hidden`), and the buttons around them have text or an `aria-label`.
- **Theme:** light for now, following the layout of the design mockups. Colors come from the tokens, so a dark theme later means a second set of token values.
- The status `Badge` always contains the status text.

### Responsive layout (web and mobile)

- Mobile first, using Tailwind breakpoints. One column on phones.
- **Properties list:** rows that work at any width (address and unit count on the left, balance and chevron on the right).
- **Property details:** unit cards and fee cards stack in one column and work the same from phone to desktop. The header wraps instead of overflowing.
- **Modals:** nearly full width on phones (a 1 rem margin), with touch targets of at least 44px. Inputs use mobile-friendly types (`type="date"`, `inputMode="decimal"` for amount).
- **Navigation:** a sidebar from the `md` breakpoint up, and a slim top bar with a menu button below it. The username and Sign out stay reachable on small screens.
- No horizontal page scroll at 360px wide. Checked at 360px and 1280px.

### Validation schemas (Zod)

- One schema file per form in `src/schemas/` (`payment.ts`, `login.ts`, `property.ts` for add property and add unit). All client rules live there, and TypeScript types come from the schema with `z.infer`.
- Schemas check format only:
  - payment: amount is a positive number with at most 2 decimals, date is present and is a real calendar date (the "not in the future" rule is server-only, because it depends on the office's time zone, not the browser's), method is one of check, cash or card, reference is at most 50 characters
  - login: username and password are required
  - add property: an address, at least one unit, each unit label filled in and at most 20 characters, and no repeated label (an error on the second one)
  - add unit: a label, at most 20 characters
- On submit, the schema runs first. Its errors show next to the fields with no request sent. If it passes, the request goes to the server, and the server's field errors show in the same places.
- **The server stays the authority.** Rules that need data (overpayment against the balance, unknown fee, all import rules) exist only on the server. Shared constants (allowed methods, reference length) appear in both places and are noted in both.
- The import page only checks the file type (`.json`) and size (1 MB). The server validates the content.

### Sign-in

- `LoginPage` posts to `POST /api/auth/login/`. On success it stores the token and username and goes to `/`. On failure it shows `error.fields.non_field_errors` (wrong credentials) or `error.message` (for example when too many attempts are made).
- The token is kept in `localStorage` and sent by `request()` as `Authorization: Token <token>`. Known trade-off: it is exposed if the site has an XSS bug ([DESIGN.md](../DESIGN.md)).
- A `401` from any request clears the token and redirects to `/login`.
- The sidebar (or the phone menu) shows the signed-in username and a "Sign out" button, which calls `POST /api/auth/logout/` and clears the token.
- Demo users and the password are documented in the README. A deployed instance shares its own password privately with the reviewers.

### Search and filter

- **Search properties by address:** a labeled search box on the list page sends `?search=` to the API (after a short pause while typing). Results update in place.
- **Filter units by status:** a labeled select on the property page: All statuses, Paid, Partly paid, Unpaid, Overdue. These are the same four words as on the unit pills (the server's unit `status`), so the filter always matches what is shown. It filters the already-loaded data in the browser, and shows "No units have this status." when nothing matches. "Outstanding" is only the name of the amount owed, never a status.

### Unit panels and payment history

- The property screen shows each unit as one panel whose header is a button (`aria-expanded`, `aria-controls`). One unit is open at a time.
- The unit's outstanding amount and status pill come from the server (`outstanding_balance`, `status`), so the UI never adds up money. Year coverage is the lowest and highest fee year.
- The history is not a separate screen: **View payment history** is a toggle button (`aria-expanded`) that shows or hides the payment table inside the unit panel. Each payment shows the formatted date, the year of its fee, the method, the reference, the amount, and who recorded it (the username, or "From the seed file").
- Dates are shown as "Nov 20, 2026", formatted from the `YYYY-MM-DD` text without creating a local `Date` (see API access).
- After a payment is saved, the data is refetched and the same unit stays open.

### Add property and add unit

- **Add property** (on the main screen) opens a modal with an address and a list of unit rows. It starts with one empty row. **Add unit** adds a row and the trash button removes one (the last row can't be removed). Each unit input has a label for screen readers.
- On success the modal closes and the new property's screen opens.
- **The (+) beside "Units"** opens a modal with one label field. On success the new unit is added and opened.
- The server gives every new unit the annual fees still ahead, not the ones already due ([BACKEND.md](BACKEND.md) 4.8). Staff don't enter fees, and a new property never starts with an overdue balance.
- Errors from the server (address already used, label already in the property) show beside the field.

### Payment form

- Posts to `POST /api/fees/{id}/payments/`.
- The modal shows "Unit 1B . 2027 Fee" and the remaining balance. **Date received is prefilled with the office's today** (`as_of` from the server, not the browser's date, which could differ near midnight) and can't be set after it (`max`). The amount has a "$" prefix, and the focus starts on the amount. A **Full amount** button beside it fills in the whole remaining balance (the balance text from the server, not a calculation) and puts the focus back on the field. The amount can still be edited, and the server checks it like any other.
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
- The sign-in error follows the same rule: errors in a `role="alert"` region. Unit headings and the "View payment history" button expose `aria-expanded`, and icon-only buttons (add unit, close, remove unit) have an `aria-label`.
- Everything works by keyboard. The payment dialog or panel moves focus to its first field on open, returns focus to the trigger on close, and closes with Escape.
- Status is always text. Color is extra emphasis only, never the only signal.
- Field errors are linked with `aria-describedby` and set `aria-invalid`. A region with `role="alert"` announces errors to screen readers.
- Tables use real `<table>`, `<th scope>` and `<caption>` markup.
- Tailwind color pairs are chosen for enough contrast.
- Checked in a browser: the payment dialog and the upload work from the keyboard (focus moves in, Escape closes and returns focus), and every validation message sits beside its field. Still to do: listen to the errors with a screen reader.

## 7. Configuration and deployment

- `VITE_API_URL`: backend base URL, set at build time. Local with Docker Compose: `http://localhost:54800`. Production: set in the Vercel dashboard.
- Local dev origin with Docker Compose is `http://localhost:54173`. The backend must allow it through CORS ([BACKEND.md](BACKEND.md)).
- **Vercel:** project root is `frontend/`. `vercel.json` rewrites every route to `index.html`.
- **Docker Compose:** the `frontend` service runs the Vite dev server on port 5173 inside the container, published as 54173 ([DESIGN.md](../DESIGN.md)).
- CI runs the type check and the production build, which also guards the Vercel build.

## 9. Improvements after the first build

Changes made after the first version of the code was generated, based on feedback from using it. The sections above describe the first build.

### 9.1 Annual fees in the add forms

- **Add property** and **Add unit** each have an **Annual fees** section: one row per fee, with the titles Year applicable, Amount and Due date, with **Add fee** and a remove button on each row. A property's fees apply to every unit in the form.
- The rows start pre-filled with the default fees (`GET /api/fee-schedule/`: the years still ahead). Staff can edit, add or remove rows. Removing every row creates the unit without fees. The submit button waits until the defaults have loaded.
- A row whose due date is before today (office date, from the same endpoint) shows "This due date has passed, so this fee will show as Overdue right away." It is still allowed, for late registrations.
- Format checks run in the browser first (`schemas/fees.ts`: 4-digit year, amount with up to 2 decimals above zero, a date, no repeated year). The server stays the authority, and its errors (`fees[0].amount`) show under the right row.
- After saving, the property page (or the new unit, opened) shows the configured fees as Unpaid with the full amount as the balance.
- Shared parts: `components/FeeScheduleFields.tsx`, `hooks/useFeeRows.ts`, `schemas/fees.ts`.

### 9.2 Reviewer guide on the import page

- `/import` ends with a short, friendly note to the reviewer (`components/ImportGuide.tsx`): why the upload exists (test data for the exam, same import as the seed file), what to expect (all or nothing, safe to repeat, add only), what a file may and may not contain, and a small example file.
- It is static text, so it adds no API call. The accepted and rejected lists follow the rules in `services/importing.py` (docs/BACKEND.md 4.4), so update both if the import rules change.

### 9.3 Screen reader improvements

A review of the forms and their messages found gaps, which were fixed:

- **Sign-in and import:** a validation error now shows a summary alert (`role="alert"`) and moves the focus to the first invalid field. Before, the field message appeared silently and the focus stayed on the button. Shared by `components/FormErrorSummary.tsx`.
- **Required fields:** every field that is not marked optional is `aria-required` (done once in `Field`).
- **Adding and removing rows** (units, annual fees): the focus moves to the new row, or back to the Add button after a removal, and an always-present status line says what happened ("Fee 2 added.").
- **After saving:** the confirmation message receives the focus. A saved payment can remove the button that opened the dialog, which would otherwise leave the focus lost.
- **Changing page:** the focus moves to the page heading (and waits for it while the page loads), so the new page is announced. A fresh page load is left alone.
- **Names:** the "Full amount" button's accessible name now starts with its visible words. The payment form also lists a server error for a field it doesn't have, so nothing is silent.

**Checked in a real browser** (Chrome, through the accessibility tree): accessible names, descriptions, invalid and required state of the fields, where the focus lands, which alerts and status messages exist, a focus trap in the dialogs, a phone-width layout, and colour contrast of the rendered text (all at least 4.5:1).

**Not covered:** what a screen reader actually says. That needs VoiceOver, especially for how it handles an alert and a focus move happening together.

