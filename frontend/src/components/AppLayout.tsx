import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { cn } from "../lib/cn";
import { Button } from "./ui/Button";

/** Styles a navigation link; the current page is also marked with aria-current by NavLink. */
function navLinkClasses({ isActive }: { isActive: boolean }): string {
  return cn(
    "rounded-md px-3 py-2 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
    isActive ? "bg-muted text-foreground" : "text-muted-foreground hover:text-foreground",
  );
}

/** The frame around every signed-in page: skip link, header with navigation and sign-out, and the page itself. */
export function AppLayout() {
  const { username, signOut } = useAuth();
  const navigate = useNavigate();

  /** Signs out on the server and in the browser, then shows the sign-in page. */
  async function handleSignOut() {
    await signOut();
    navigate("/login", { replace: true });
  }

  return (
    <div className="min-h-screen">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-10 focus:rounded-md focus:bg-background focus:px-3 focus:py-2 focus:ring-2 focus:ring-ring"
      >
        Skip to main content
      </a>
      <header className="border-b">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
          <Link to="/" className="text-base font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
            Port Calder Rental Registry
          </Link>
          <nav aria-label="Main" className="flex items-center gap-1">
            <NavLink to="/" end className={navLinkClasses}>
              Properties
            </NavLink>
            <NavLink to="/import" className={navLinkClasses}>
              Import
            </NavLink>
          </nav>
          <div className="flex items-center gap-3">
            <span className="text-sm text-muted-foreground">
              Signed in as <strong className="font-semibold text-foreground">{username}</strong>
            </span>
            <Button variant="outline" onClick={handleSignOut}>
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-6xl px-4 py-6">
        <Outlet />
      </main>
    </div>
  );
}
