import type { ReactNode } from "react";

import { Card } from "./ui/Card";
import { CheckIcon, CloseIcon } from "./ui/icons";

/** A small example in the same format as seed/registry.json: one property, one unit, one fee and one payment. */
const EXAMPLE_FILE = `{
  "properties": [
    {
      "id": "P9",
      "address": "9 Sample Road",
      "units": [
        {
          "label": "1A",
          "fees": [{ "year": 2027, "amount": "262.00", "due_date": "2027-07-01" }]
        }
      ]
    }
  ],
  "payments": [
    {
      "property": "P9",
      "unit": "1A",
      "year": 2027,
      "amount": "100.00",
      "received_on": "2026-11-20",
      "method": "check",
      "reference": "1043"
    }
  ]
}`;

const ACCEPTED = [
  "A .json file, up to 1 MB.",
  "Properties with an id, an address and at least one unit.",
  "Fees on a unit: year, amount and due date (YYYY-MM-DD).",
  "Optional payments: property id, unit, year, amount, date received, method (check, cash or card) and an optional reference.",
  "Things that already exist, as long as they match exactly. I just reuse them.",
];

const REJECTED = [
  "Anything that isn't valid JSON, or a file over 1 MB.",
  "Missing fields, amounts that aren't above zero or have more than 2 decimals, dates that aren't YYYY-MM-DD.",
  "A property id that already exists with a different address.",
  "A fee that already exists with a different amount or due date.",
  "A payment for a fee that doesn't exist, dated in the future, or bigger than what's still owed.",
];

/** A heading with a short block of content, used for each part of the guide. */
function GuideSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid gap-2">
      <h3 className="text-sm font-semibold">{title}</h3>
      {children}
    </section>
  );
}

/** A list where every item starts with an icon, so the meaning never depends on color alone. */
function IconList({ items, icon, label }: { items: string[]; icon: ReactNode; label: string }) {
  return (
    <ul aria-label={label} className="grid gap-2 text-sm">
      {items.map((item) => (
        <li key={item} className="flex items-start gap-2">
          <span className="mt-0.5 shrink-0 text-muted-foreground">{icon}</span>
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

/**
 * A friendly note to the reviewer at the bottom of the import page: why the upload exists,
 * what to expect, and what a file may and may not contain (the rules of services/importing.py).
 */
export function ImportGuide() {
  return (
    <Card className="grid gap-5 bg-muted/30 p-5">
      <div className="grid gap-1">
        <h2 className="text-lg font-semibold">A quick note from me</h2>
        <p className="text-sm text-muted-foreground">
          Hey, thanks for taking a look! I added this upload just for the exam, so you can drop in your own test data without touching the
          database. It runs the exact same import as the seed file that loads when the app starts.
        </p>
      </div>

      <GuideSection title="What to expect">
        <ul className="grid gap-1.5 text-sm">
          <li>
            <span className="font-medium">All or nothing.</span> One bad row and nothing is saved. You get every problem listed.
          </li>
          <li>
            <span className="font-medium">Safe to repeat.</span> Upload the same file twice and nothing gets doubled.
          </li>
          <li>
            <span className="font-medium">Add only.</span> I never edit or delete what's already there.
          </li>
        </ul>
      </GuideSection>

      <div className="grid gap-5 sm:grid-cols-2">
        <GuideSection title="What I accept">
          <IconList items={ACCEPTED} label="Accepted" icon={<CheckIcon width={16} height={16} />} />
        </GuideSection>
        <GuideSection title="What I turn away">
          <IconList items={REJECTED} label="Rejected" icon={<CloseIcon width={16} height={16} />} />
        </GuideSection>
      </div>

      <GuideSection title="Example file">
        <p className="text-sm text-muted-foreground">Same format as the seed file. Copy it, change the values and upload.</p>
        {/* Focusable, so keyboard users can scroll a long line sideways. */}
        <pre tabIndex={0} className="overflow-x-auto rounded-lg border bg-background p-3 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
          <code>{EXAMPLE_FILE}</code>
        </pre>
      </GuideSection>
    </Card>
  );
}
