# Port Calder rental registry

Port Calder's Rental Housing Office registers every rental unit in the city and charges an annual
registration fee for each one. Today the office tracks fees and payments in spreadsheets. Your job is
to build a small internal tool for the office's staff, from the database to the screen, and to show
us how you work while you do it.

## What you're building

- A property has an address and one or more units.
- Each unit is charged a registration fee for each year it is registered. The seed data has fees
  for two years, each with an amount and a due date.
- Staff record payments as they arrive: the amount, the date it was received, the method (check, cash
  or card) and an optional reference such as a check number. A payment is recorded against one
  unit's fee for one year.
- Each fee has one of four statuses: paid, partly paid, unpaid or overdue. A fee is overdue once its
  due date has passed and it is not fully paid.

Use Django with Django REST Framework for the API, React with TypeScript for the UI, and PostgreSQL
for the database. We suggest Vite for the frontend, but any React setup is fine.

## Required

1. The seed data loads as part of starting the app.
2. A properties list showing each property's address, number of units and total outstanding
   balance.
3. A property screen showing each unit with its fees: year, amount, due date, amount paid, balance
   and status.
4. Staff can record a payment. The server checks it and refuses bad input with a clear message, the
   form shows that message next to the field it's about, and the balances update after a payment
   is saved.
5. Backend tests for the payment rules and the balance math.
6. The whole app starts with one command, for example `docker compose up`, including the database,
   migrations and seed data. It must start on Apple Silicon and on x86 Linux, using Docker with
   Compose v2.
7. A GitHub Actions workflow that runs your tests on every push.
8. Accessibility basics: every form field has a label, everything works from the keyboard, status
   is shown as text and never by color alone, and form errors are announced to screen readers.

## Optional

Pick any of these, or none:

- A frontend test of the payment form.
- A payment history for each unit on the property screen.
- Deploy it to a free hosting tier and send us the URL.
- Filter units by status, or search properties by address.
- Staff sign-in.
- Record who entered each payment and when.
- Add a property and its units from the UI.
- Generate next year's fees for every unit.

Extras are not scored by count. Skipping all of them is a fine choice.

## Things we left open

Some things in this brief are unspecified on purpose. When you hit one, decide, and write down what
you decided and why in DESIGN.md.

## What to hand in

- `DESIGN.md`, committed before your application code. Cover the data model, the API endpoints, the
  screens (a rough sketch is fine), your decisions on anything the brief left open, what you plan to
  cut, and a short plan for running this in production for a real city.
- `AI_NOTES.md`. See the next section.
- `README.md`, replacing this brief: how to run it, what's done, what you cut, what you'd do next,
  and how long you actually spent.
- Your git history. Commit as you go and don't squash, so we can see how the work progressed.

## Using AI

Use AI tools the way you normally would. We expect you to.

In `AI_NOTES.md`, tell us:

- which tools you used and how you set them up, such as instruction files, rules or agents
- how you split the work between you and the AI
- two places where it helped
- at least one place where you corrected or rejected what it produced, and why
- how you checked the code it wrote

If your tool can export its conversation transcripts, you're welcome to include them. They're not
required.

## Time and logistics

Spend about 2 hours. Stop at 2 hours, even if you're not finished, and write down what you'd do
next. An unfinished submission with clear notes is better than a finished one that took all weekend.

Send it back within 7 days of receiving this brief, as a private GitHub repository shared with
`rragu88`, or as a zip file that includes the `.git` folder.

Questions go to `rragusa@ecometricx.com`. Asking one is fine and won't count against you.

## What happens next

We'll set up a 60-minute call. You'll walk us through what you built, we'll talk about the choices
you made, and then we'll build something small on top of it together, using your AI tools the same
way you did here.

We read `DESIGN.md`, `AI_NOTES.md` and your git history as closely as the code. We're more
interested in your decisions and how you reached them than in polish.

## The seed file

`seed/registry.json` holds three properties with eleven units, fees for 2026 and 2027, and fifteen
payments. One unit was registered in 2027, so it has only that year's fee. Amounts are strings with two decimal places, such as `"250.00"`, and dates are ISO 8601
(`YYYY-MM-DD`). Each payment names its fee by property id, unit label and year.
