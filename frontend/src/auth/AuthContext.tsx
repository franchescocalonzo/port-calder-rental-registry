import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { login, logout } from "../api/endpoints";
import { setUnauthorizedHandler } from "../api/request";
import { clearStoredSession, readStoredSession, storeSession, type StoredSession } from "./tokenStorage";

interface AuthContextValue {
  /** The signed-in user's name, or null when signed out. */
  username: string | null;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

/** Holds who is signed in, and signs the user out when the API says the token is no longer valid. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<StoredSession | null>(readStoredSession);

  /** Forgets the session in the browser (does not call the server). */
  const clearSession = useCallback(() => {
    clearStoredSession();
    setSession(null);
  }, []);

  // A 401 from any request means the token is no longer valid, so go back to sign-in.
  useEffect(() => {
    setUnauthorizedHandler(clearSession);
    return () => setUnauthorizedHandler(null);
  }, [clearSession]);

  const signIn = useCallback(async (username: string, password: string) => {
    const result = await login(username, password);
    const newSession = { token: result.token, username: result.username };
    storeSession(newSession);
    setSession(newSession);
  }, []);

  const signOut = useCallback(async () => {
    try {
      await logout();
    } catch {
      // The token may already be invalid. Signing out in the browser is what matters.
    }
    clearSession();
  }, [clearSession]);

  const value = useMemo(() => ({ username: session?.username ?? null, signIn, signOut }), [session, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Access to the sign-in state. Must be used inside AuthProvider. */
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}
