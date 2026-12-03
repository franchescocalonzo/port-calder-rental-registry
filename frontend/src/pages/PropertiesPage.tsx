import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { listProperties } from "../api/endpoints";
import { AddPropertyDialog } from "../components/AddPropertyDialog";
import { ErrorNotice } from "../components/ErrorNotice";
import { LoadingNotice } from "../components/LoadingNotice";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ChevronRightIcon, PlusCircleIcon, SearchIcon } from "../components/ui/icons";
import { Input } from "../components/ui/Input";
import { useDebouncedValue } from "../hooks/useDebouncedValue";
import { useDocumentTitle } from "../hooks/useDocumentTitle";
import { useResource } from "../hooks/useResource";
import { formatMoney, isZeroMoney, pluralize } from "../lib/format";
import type { PropertySummary } from "../types/api";

/** One property row: address and unit count on the left, the outstanding balance and a chevron on the right. */
function PropertyRow({ property }: { property: PropertySummary }) {
  return (
    <li>
      <Link
        to={`/properties/${property.id}`}
        className="flex items-center justify-between gap-4 rounded-lg px-2 py-4 hover:bg-muted/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span>
          <span className="block text-lg font-semibold">{property.address}</span>
          <span className="block text-sm text-muted-foreground">{pluralize(property.unit_count, "unit")}</span>
        </span>
        <span className="flex items-center gap-3">
          <span className="text-right">
            <span className="block text-lg font-semibold">{formatMoney(property.outstanding_balance)}</span>
            <span className="block text-sm text-muted-foreground">{property.status === "paid" ? "Paid" : "Outstanding"}</span>
            {!isZeroMoney(property.overdue_balance) && (
              <span className="block text-xs font-medium text-destructive">Overdue {formatMoney(property.overdue_balance)}</span>
            )}
          </span>
          <ChevronRightIcon className="shrink-0 text-muted-foreground" />
        </span>
      </Link>
    </li>
  );
}

/** The main screen: the properties with their outstanding balance, a search box and "Add property". */
export function PropertiesPage() {
  useDocumentTitle("Properties");
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const debouncedSearch = useDebouncedValue(search.trim(), 300);
  const { data, error, loading } = useResource((signal) => listProperties(debouncedSearch, signal), [debouncedSearch]);

  /** After a property is created, close the modal and open the new property. */
  function handleCreated(property: PropertySummary) {
    setAddOpen(false);
    navigate(`/properties/${property.id}`);
  }

  return (
    <Card className="p-4 sm:p-6">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Rental Registry</h1>
        <span className="rounded-full border border-success/40 bg-success/10 px-3 py-1 text-sm font-semibold text-success">Properties</span>
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-3">
        <div className="relative min-w-0 flex-1 basis-56">
          <label htmlFor="property-search" className="sr-only">
            Search property address
          </label>
          <SearchIcon className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
          <Input
            id="property-search"
            type="search"
            className="pl-10"
            placeholder="Search property address..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            autoComplete="off"
          />
        </div>
        <Button variant="ghost" aria-haspopup="dialog" onClick={() => setAddOpen(true)}>
          <PlusCircleIcon /> Add property
        </Button>
      </div>

      <div className="mt-5 flex justify-between border-b pb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
        <span>Property</span>
        <span>Units &middot; Outstanding</span>
      </div>

      {error && (
        <div className="mt-4">
          <ErrorNotice error={error} />
        </div>
      )}
      {loading && !data && <LoadingNotice label="Loading properties" />}
      {data && data.results.length === 0 && (
        <p role="status" className="py-6">
          No properties match your search.
        </p>
      )}
      {data && data.results.length > 0 && (
        <ul aria-label="Properties" className="divide-y">
          {data.results.map((property) => (
            <PropertyRow key={property.id} property={property} />
          ))}
        </ul>
      )}

      <AddPropertyDialog open={addOpen} onClose={() => setAddOpen(false)} onCreated={handleCreated} />
    </Card>
  );
}
