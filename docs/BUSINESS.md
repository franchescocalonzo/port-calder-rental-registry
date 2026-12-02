# BUSINESS.md: What we are solving and why

Part of the design set. Overview: [DESIGN.md](../DESIGN.md). Exam brief: [materials/README.md](../materials/README.md).

## 1. The problem

Port Calder's Rental Housing Office registers every rental unit in the city and charges an annual registration fee for each one. Today the office tracks fees and payments in spreadsheets. That causes:

- **No single view of who owes what.** Overdue fees are hard to spot.
- **Manual balance math.** Split and partial payments are easy to add up wrong.
- **No validation at entry.** Overpayments, wrong years and bad dates get in unnoticed.
- **No safe way to load existing records.** Data lives in files, not a system.

## 2. Who uses it

Office staff (internal tool). Staff sign in with their own account. One role in the first version: any signed-in user can see balances, record payments and import files. No public or owner-facing access.

## 3. Goals

1. See each property's total outstanding balance at a glance.
2. Drill into a property and see every unit's fees with amount paid, balance and a clear status.
3. Record payments as they arrive. The server refuses bad input with a clear message, and balances update immediately.
4. Load registry data from a file in a known format, either at startup or by manual upload, without leaving half-loaded data behind.
5. Only signed-in staff can see or change data, and every payment shows who entered it and when.
6. Find things quickly: search properties by address, filter units by status, and see each fee's payment history.
7. Register new properties and units from the screen. A new unit is charged the annual fees that are still ahead, not the ones already due.

Not goals for the first version: owner portals, online payment, reminders and letters, reporting, multi-city support. See "What we cut" in [DESIGN.md](../DESIGN.md).

## 4. Domain glossary

| Term | Meaning |
|---|---|
| Property | A building with an address and one or more units |
| Unit | A rental unit inside a property, identified by a label (1A, B, 101) |
| Fee | The annual registration fee for one unit for one year, with an amount and a due date |
| Payment | Money received against one unit's fee for one year: amount, date received, method (check, cash, card), optional reference such as a check number. Also records who entered it and when. |
| Amount paid | Sum of the payments on a fee |
| Balance | Fee amount minus amount paid |
| Outstanding balance | Sum of balances across a property's fees |

## 5. Business rules

| Rule | Detail |
|---|---|
| Fee per unit per year | A unit has at most one fee for a given year. A unit may start in a later year (unit C at 48 Harbor View Road only has 2027). |
| Payments are partial-friendly | A fee can be paid in several payments. |
| Status | Every fee has one of four statuses: `paid`, `partly paid`, `unpaid`, `overdue`. |
| Overdue | A fee is overdue once its due date has passed and it is not fully paid. It takes priority over partly paid and unpaid. |
| No overpayment | A payment can't exceed the remaining balance. |
| Prepayment allowed | A fee can be paid before its due date. The seed data has examples. |
| Reference optional | Cash and card payments often have no reference. |
| Fees for a new unit | A new unit gets one fee for each year the registry charges, at that year's usual amount and due date, but only for years whose due date has not passed. A fee that was already due before the unit was added is not charged. |
| Sign-in required | Every screen and endpoint except sign-in needs a signed-in staff user. |
| Who entered a payment | The server records the signed-in user's id and the time. The client can't set it. Payments loaded by the startup seed have no user. |
| Money precision | Two decimal places. All money math is exact (decimal, never floating point). |

Technical detail for each rule: [BACKEND.md](BACKEND.md).

## 6. What the seed data should show

The seed export is dated 2026-11-20. It has 3 properties, 11 units, 21 fees (2026 and 2027) and 15 payments. All 2026 fees are due 2026-07-01 and all 2027 fees on 2027-07-01.

The numbers below are as of the export date (2026-11-20). They hold for any date up to 2027-07-01. After that the 2027 fees start to become overdue, so the tests pin the date with `REGISTRY_TODAY`.

Expected outstanding balances after loading:

| Property | Units | Outstanding balance |
|---|---|---|
| P1: 120 Oak Street | 4 | 936.00 |
| P2: 48 Harbor View Road | 3 | 780.00 |
| P3: 7 Calder Mill Lane | 4 | 1036.00 |

Expected overdue 2026 fees (past due and not fully paid):

| Unit | Left to pay | Status |
|---|---|---|
| P1 / 2A | 250.00 (nothing paid) | Overdue |
| P2 / A | 125.00 (125.00 of 250.00 paid) | Overdue |
| P3 / 202 | 250.00 (nothing paid) | Overdue |

Cases in the data that the tool must handle:

- **Exact money math:** P1 / 1B 2026 is paid in three parts (30.04 + 70.07 + 149.89) and must show **paid**. With floating point it would be 249.99999999999997 and wrongly show as partly paid.
- **Split payments:** P3 / 101 2026 (125.00 + 125.00).
- **Prepayments:** 2027 fees paid in November 2026.
- **Partial payments:** P1 / 2B 2027, P2 / A 2026, P2 / C 2027.
- **No reference:** cash and card payments.
- **Unit with one year only:** P2 / C.

## 7. Success looks like

- A staff member can answer "who owes what and who is late?" in seconds, without a spreadsheet.
- A payment recorded in the tool shows the right balance and status immediately, and a bad one is rejected with a message next to the field.
- The seed numbers above match what the tool shows.
- Loading a file is all-or-nothing, and loading it twice doesn't duplicate payments.
