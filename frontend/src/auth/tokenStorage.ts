/**
 * Keeps the sign-in token in the browser's localStorage.
 * Known trade-off (docs/DESIGN.md): a token in localStorage is exposed if the site has an XSS bug.
 * Every access is wrapped in try/catch, because storage can be blocked (private windows, blocked site data).
 */
const TOKEN_KEY = "registry.token";
const USERNAME_KEY = "registry.username";

export interface StoredSession {
  token: string;
  username: string;
}

/** Reads the saved session, or null when nobody is signed in. */
export function readStoredSession(): StoredSession | null {
  try {
    const token = localStorage.getItem(TOKEN_KEY);
    const username = localStorage.getItem(USERNAME_KEY);
    return token && username ? { token, username } : null;
  } catch {
    return null;
  }
}

/** Returns just the token, for the API client. */
export function getStoredToken(): string | null {
  return readStoredSession()?.token ?? null;
}

/** Saves the session after a successful sign-in. */
export function storeSession(session: StoredSession): void {
  try {
    localStorage.setItem(TOKEN_KEY, session.token);
    localStorage.setItem(USERNAME_KEY, session.username);
  } catch {
    // Storage is blocked: the session lasts until the page is closed.
  }
}

/** Forgets the session. */
export function clearStoredSession(): void {
  try {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USERNAME_KEY);
  } catch {
    // Nothing to clear.
  }
}
