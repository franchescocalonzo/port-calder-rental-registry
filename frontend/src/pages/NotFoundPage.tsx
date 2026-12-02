import { Link } from "react-router-dom";

import { buttonClasses } from "../components/ui/Button";
import { useDocumentTitle } from "../hooks/useDocumentTitle";

interface NotFoundPageProps {
  /** What was not found. Defaults to the page itself. */
  message?: string;
}

/** Shown for unknown addresses, and when a property does not exist. */
export function NotFoundPage({ message = "The page you are looking for doesn't exist or was moved." }: NotFoundPageProps) {
  useDocumentTitle("Page not found");
  return (
    <div className="mx-auto grid max-w-md justify-items-center gap-4 px-4 py-16 text-center">
      <p className="text-5xl font-bold text-muted-foreground" aria-hidden="true">
        404
      </p>
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="text-muted-foreground">{message}</p>
      <Link to="/" className={buttonClasses("primary")}>
        Back to properties
      </Link>
    </div>
  );
}
