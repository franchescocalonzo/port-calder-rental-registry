

# AI_NOTES.md


## Creating Design.md 

Status: the backend, frontend, Docker setup and CI are built and checked. The deployment (Render and Vercel) is not done yet, and no screen reader check has been done yet.

## 1. Tools and setup

**Tool:** Claude Code (the CLI), running Sonnet 5.5. I used it as a development assistant for reading the brief, researching, writing the design docs, and then writing the code from those docs.

**How I set it up**

- **Global instruction file (`~/.claude/CLAUDE.md`).** My personal rules for the assistant. The ones that mattered here:
  - Plan first for anything non-trivial, and wait for my approval before editing.
  - Keep answers simple and direct, and recommend one option instead of listing many.
  - Ask me before adding any new package.
  - Never commit or stage unless I ask, and no AI attribution in commit messages.
  - I sometimes write in Taglish. It replies in English.
- **Coding style file.** `~/.claude/coding-style.md` is my global style guide. I put a copy in this repo at [docs/CODING_STYLE.md](docs/CODING_STYLE.md) so it is visible to reviewers. It covers small functions per business step, descriptive names, and docstrings. I added a rule that important business operations get numbered comments that explain why each step exists (for example `# 2. Update the running balance`). I also added a "Principles" section that applies to this repo only: readability over cleverness, small single-purpose functions, business-context comments, no overengineering, proper error handling, transactions and tests.
- **Plan mode.** I started the project in Claude Code's plan mode, so nothing could be edited until I approved the plan.
- **Web search.** The assistant looked things up for me when I asked for research (Render's free tier, how payment APIs shape errors).
- **No agents, custom skills or MCP integrations** were used.

**How AI was used:** reading the brief and seed file, checking the seed data, researching, drafting the design docs, and then building the app phase by phase from those docs: the backend foundation, the business services, the API, the tests, Docker, CI, and the frontend. It also ran the checks listed in section 5. The plan it followed is `docs/IMPLEMENTATION.md`.

## 2. How I worked with AI

**I started with the problem, not the code.** Before any technical choices I wanted to understand what the system is for: a small office tracks yearly registration fees per rental unit in spreadsheets, and staff need to see who owes what and record payments safely. I imagined using it as an office staff member first. That is written up in [docs/BUSINESS.md](docs/BUSINESS.md).

**Then the technical side.** Once the purpose was clear I went deeper into requirements: what is required and optional in the brief ([materials/README.md](materials/README.md)), the business rules (status, overdue, overpayment, payment methods), and what to include or cut. I did not want to code before knowing what we were building and why.

**How decisions got made.** The AI proposed options and I picked. For example:

- I chose the stack: React, TypeScript, Vite, Tailwind, Django, DRF, PostgreSQL, with Vercel for the frontend and Render for the backend.
- I chose to add sign-in with demo users, payment history, search and filter, who entered each payment (a user id), and deployment as optional items.
- I chose to let staff upload a registry file manually, in the same format as the seed.
- I picked the log format (`key=value`) from three options the AI gave me.
- I decided how the docs are split: `DESIGN.md` as the overview, with separate business, exam, backend and frontend files.

**My role.** The AI drafts and researches. I review every doc, decide what goes in, and tell it when something should not be there. Nothing is committed unless I ask.

## 3. Where AI helped

**Checking the seed data.** I needed to know what the screens should show before building anything. The AI read `seed/registry.json` and the brief, then ran a small Python script to work out each fee's paid amount, balance and status. That gave me expected totals per property (936.00, 780.00 and 1036.00) and the list of overdue fees (P1/2A, P2/A, P3/202). It also found a trap: the three payments for P1/1B 2026 add up to exactly 250.00 with decimals, but the script got 249.99999999999997 with floats, so the unit would wrongly look partly paid. That is why the design uses `DecimalField` everywhere and why a test for it is in the plan.

**Researching Render for the backend.** I wanted a smooth deploy later. The AI checked Render's docs and found two things that changed the plan: free web services sleep after 15 minutes idle, and free Render Postgres expires after 30 days with no backups. Because of that I planned a non-expiring managed Postgres instead, and the README will warn reviewers about the slow first request. The details are in the deployment sections of [DESIGN.md](DESIGN.md) and [docs/BACKEND.md](docs/BACKEND.md).

**Response format and N+1 queries.** I asked the AI to research standard payment API responses. It compared Stripe's error object with RFC 9457 and I kept the simple Stripe-style shape, plus a `request_id` so support can find a request in the logs. I also asked it to explain the N+1 query problem in more detail. That discussion led to the balance table below.

## 4. Where I corrected or rejected AI suggestions

- **Exam requirements notes.** The AI tried to edit my notes file of the exam's requirements to mark the optional items as planned. I rejected that edit. That file is only what the exam gives us, so the plan changes belong in `DESIGN.md` and the other docs. I keep that file for myself and don't commit it.
- **Unneeded explanation in the docs.** The AI added a paragraph on why Vercel isn't used for the backend. I asked for it to be removed. It was useful to hear, but it didn't belong in the design docs.
- **shadcn/ui.** The AI planned to use the shadcn component library with Radix and several extra packages. I wanted the shadcn look but a simpler setup, so we switched to plain Tailwind written in the shadcn style. It uses native `<dialog>` and `<select>`, with no component library. It also meant dropping shadcn's form helper, which would have needed another form library.
- **Balances stored in a table.** The AI first designed balances as always calculated, never stored, with query tricks to avoid N+1. I wanted a separate table that keeps the running balance so the UI never sums the ledger. We changed the design to a `FeeBalance` table. The AI suggested updating it in the payment service inside the same transaction, instead of a database trigger, because it is easier to read and test. That is what the docs say now, and I can revisit it.
- **Scope of the coding rules.** When the AI suggested adding my rules to my global file, I said the "and tests" principle applies to this repo only, since my global rules say not to add tests in legacy projects. So it is only in `docs/CODING_STYLE.md`. I also wanted that file visible in the repo, not hidden in my home folder.
- **Where the AI asked me to decide, I did.** I did not accept its defaults on the optional items. I picked which ones to build, and added the sign-in and "who entered it" idea myself so I can show different users using the same endpoints.

## 5. How I reviewed the work

This section covers how the design docs were checked. How the code was checked is not written up here yet.

- **Against the brief.** I had the AI read both the `.docx` and the `README.md` brief, and I checked that the required items and the deliverables are all covered in the docs.
- **Against the data.** I cross-checked the expected balances and statuses by running the seed through a script (see section 3), not just by reading the JSON.
- **Business rules and edge cases in the docs.** I went through the rules the design has to handle: split payments, prepayments, overpayment, overdue on the due date versus the day after, dates and time zones, and the payment methods. I also had the AI re-read the backend design to look for gaps, which turned up the health check, startup checks, login throttling, and the time-zone handling.
- **Reading the AI's output.** I reviewed each doc change before moving on, and asked for changes where it didn't fit (section 4).


____

### Generating code