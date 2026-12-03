import { useEffect, useState, type ReactNode } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { cn } from "../lib/cn";
import { BuildingIcon, HomeIcon, LogOutIcon, MenuIcon, UploadIcon, UserCircleIcon } from "./ui/icons";

const NAV_ITEM_CLASSES =
  "flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

/** The logo and the name of the app. It links to the main screen. */
function Brand() {
  return (
    <Link to="/" className="flex items-center gap-3 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
      <BuildingIcon width={32} height={32} className="shrink-0" />
      <span>
        <span className="block text-lg font-semibold leading-tight">Port Calder</span>
        <span className="block text-sm text-muted-foreground">Rental Registry</span>
      </span>
    </Link>
  );
}

/** One link of the sidebar. The current page is highlighted and marked with aria-current. */
function NavItem({ to, current, icon, children }: { to: string; current: boolean; icon: ReactNode; children: ReactNode }) {
  return (
    <Link
      to={to}
      aria-current={current ? "page" : undefined}
      className={cn(NAV_ITEM_CLASSES, current ? "bg-info/10 text-info" : "text-muted-foreground hover:bg-muted hover:text-foreground")}
    >
      {icon}
      {children}
    </Link>
  );
}

interface SidebarMenuProps {
  username: string | null;
  onSignOut: () => void;
}

/** The links and the signed-in user, used in the sidebar on large screens and in the menu on phones. */
function SidebarMenu({ username, onSignOut }: SidebarMenuProps) {
  const { pathname } = useLocation();
  // Properties stays highlighted on a property's own screen too.
  const onProperties = pathname === "/" || pathname.startsWith("/properties");
  return (
    <>
      <nav aria-label="Main" className="grid gap-1">
        <NavItem to="/" current={onProperties} icon={<HomeIcon />}>
          Properties
        </NavItem>
        <NavItem to="/import" current={pathname.startsWith("/import")} icon={<UploadIcon />}>
          Import
        </NavItem>
      </nav>
      <div className="mt-auto grid gap-1 border-t pt-4">
        <p className="flex min-h-11 items-center gap-3 px-3 text-sm">
          <UserCircleIcon className="shrink-0" />
          <span>
            <span className="sr-only">Signed in as </span>
            {username}
          </span>
        </p>
        <button type="button" onClick={onSignOut} className={cn(NAV_ITEM_CLASSES, "w-full text-left text-muted-foreground hover:bg-muted hover:text-foreground")}>
          <LogOutIcon />
          Sign out
        </button>
      </div>
    </>
  );
}

/**
 * The frame around every signed-in page: a sidebar on large screens (logo, Properties, Import, the signed-in
 * user and Sign out), and on a phone a slim top bar whose menu button opens the same links.
 */
export function AppLayout() {
  const { username, signOut } = useAuth();
  const navigate = useNavigate();
  const { pathname, key: locationKey } = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  // Going to another page closes the phone menu.
  useEffect(() => setMenuOpen(false), [pathname]);

  // After moving to another page inside the app, the focus goes to that page's heading, so a screen reader
  // announces the new page and a keyboard user starts at the content. A fresh page load (key "default") is left alone.
  // A page that loads its data first has no heading yet, so the focus waits for it (and gives up after a few seconds).
  useEffect(() => {
    if (locationKey === "default") {
      return;
    }
    const main = document.getElementById("main");
    const focusHeading = (): boolean => {
      const heading = document.querySelector<HTMLElement>("#main h1");
      if (!heading) {
        return false;
      }
      heading.setAttribute("tabindex", "-1");
      heading.focus({ preventScroll: true });
      return true;
    };
    if (focusHeading() || !main) {
      return;
    }
    const observer = new MutationObserver(() => {
      // If the person has already moved the focus somewhere in the page, leave it there.
      const stillUntouched = document.activeElement === document.body || document.activeElement === main;
      if (!stillUntouched || focusHeading()) {
        observer.disconnect();
      }
    });
    observer.observe(main, { childList: true, subtree: true });
    const giveUp = window.setTimeout(() => {
      observer.disconnect();
      main.setAttribute("tabindex", "-1");
      main.focus({ preventScroll: true });
    }, 3000);
    return () => {
      observer.disconnect();
      window.clearTimeout(giveUp);
    };
  }, [pathname, locationKey]);

  /** Signs out on the server and in the browser, then shows the sign-in page. */
  async function handleSignOut() {
    await signOut();
    navigate("/login", { replace: true });
  }

  return (
    <div className="min-h-screen md:grid md:grid-cols-[16rem_minmax(0,1fr)]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-10 focus:rounded-md focus:bg-background focus:px-3 focus:py-2 focus:ring-2 focus:ring-ring"
      >
        Skip to main content
      </a>

      {/* Phone: a slim top bar with a menu button */}
      <header className="border-b md:hidden">
        <div className="flex items-center justify-between gap-3 px-4 py-3">
          <Brand />
          <button
            type="button"
            aria-expanded={menuOpen}
            aria-controls="phone-menu"
            aria-label="Menu"
            onClick={() => setMenuOpen((previous) => !previous)}
            className="inline-flex size-11 items-center justify-center rounded-lg border hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <MenuIcon />
          </button>
        </div>
        <div id="phone-menu" hidden={!menuOpen} className="grid gap-4 px-4 pb-4">
          <SidebarMenu username={username} onSignOut={handleSignOut} />
        </div>
      </header>

      {/* Large screens: the sidebar */}
      <aside className="sticky top-0 hidden h-screen flex-col gap-6 border-r bg-muted/40 p-4 md:flex">
        <Brand />
        <SidebarMenu username={username} onSignOut={handleSignOut} />
      </aside>

      <main id="main" className="w-full min-w-0 px-4 py-6 md:px-8">
        <div className="mx-auto max-w-5xl">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
