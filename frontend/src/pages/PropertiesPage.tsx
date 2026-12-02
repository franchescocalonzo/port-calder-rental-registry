import { useState } from "react";
import { Link } from "react-router-dom";

import { listProperties } from "../api/endpoints";
import { ErrorNotice } from "../components/ErrorNotice";
import { Card } from "../components/ui/Card";
import { Field } from "../components/ui/Field";
import { Input } from "../components/ui/Input";
import { Table, Td, Th } from "../components/ui/Table";
import { useDebouncedValue } from "../hooks/useDebouncedValue";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { useResource } from "../hooks/useResource";
import { formatMoney, isZeroMoney } from "../lib/format";
import type { PropertySummary } from "../types/api";

/** The balance of a property, with the overdue part beside it when there is one. */
function BalanceText({ property }: { property: PropertySummary }) {
  return (
    <>
      <span className="font-medium">{formatMoney(property.outstanding_balance)}</span>
      {!isZeroMoney(property.overdue_balance) && (
        <span className="block text-xs text-destructive md:inline md:ml-2">(overdue {formatMoney(property.overdue_balance)})</span>
      )}
    </>
  );
}

/** The properties list with the outstanding balance of each, and a search box for the address. */
export function PropertiesPage() {
  useDocumentTitle("Properties");
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search.trim(), 300);
  const { data, error, loading } = useResource((signal) => listProperties(debouncedSearch, signal), [debouncedSearch]);

  return (
    <div className="grid gap-5">
      <h1 className="text-2xl font-semibold">Properties</h1>

      <div className="max-w-md">
        <Field id="property-search" label="Search by address">
          {(control) => <Input {...control} type="search" value={search} onChange={(event) => setSearch(event.target.value)} autoComplete="off" />}
        </Field>
      </div>

      {error && <ErrorNotice error={error} />}
      {loading && !data && <p role="status">Loading properties...</p>}

      {data && data.results.length === 0 && <p role="status">No properties match your search.</p>}

      {data && data.results.length > 0 && (
        <>
          {/* Large screens: a table */}
          <Card className="hidden p-2 md:block">
            <Table>
              <caption className="sr-only">Properties and their outstanding balances</caption>
              <thead>
                <tr className="border-b">
                  <Th scope="col">Address</Th>
                  <Th scope="col">Units</Th>
                  <Th scope="col">Outstanding balance</Th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((property) => (
                  <tr key={property.id} className="border-b last:border-b-0">
                    <Th scope="row" className="font-medium text-foreground">
                      <Link to={`/properties/${property.id}`} className="underline underline-offset-4 hover:text-primary/80">
                        {property.address}
                      </Link>
                    </Th>
                    <Td>{property.unit_count}</Td>
                    <Td>
                      <BalanceText property={property} />
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>

          {/* Phones: one card per property */}
          <ul className="grid gap-3 md:hidden" aria-label="Properties">
            {data.results.map((property) => (
              <li key={property.id}>
                <Card className="p-4">
                  <Link to={`/properties/${property.id}`} className="text-base font-semibold underline underline-offset-4">
                    {property.address}
                  </Link>
                  <dl className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 text-sm">
                    <dt className="text-muted-foreground">Units</dt>
                    <dd>{property.unit_count}</dd>
                    <dt className="text-muted-foreground">Outstanding balance</dt>
                    <dd>
                      <BalanceText property={property} />
                    </dd>
                  </dl>
                </Card>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
