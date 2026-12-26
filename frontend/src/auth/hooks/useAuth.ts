import { useCallback, useEffect, useState } from "react";

import { onSessionExpired, startNewSession } from "../../shared/api/session";
import { fetchAuthStatus, login, logout } from "../services/authService";

/**
 * - `open`: the app is usable.
 * - `unverified`: the backend was unreachable, so the app is shown to report it.
 * - `login`: a login is needed before showing the app.
 * - `expired`: the session ended while the app was in use.
 */
export type AuthPhase = "checking" | "open" | "unverified" | "login" | "expired";

export interface AuthState {
  phase: AuthPhase;
  isAuthRequired: boolean;
  isSubmitting: boolean;
  error: string | null;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

export function useAuth(): AuthState {
  const [phase, setPhase] = useState<AuthPhase>("checking");
  const [isAuthRequired, setIsAuthRequired] = useState<boolean>(false);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchAuthStatus(controller.signal)
      .then((status) => {
        setIsAuthRequired(status.auth_required);
        setPhase(status.authenticated ? "open" : "login");
      })
      .catch(() => {
        // Backend unreachable: the app itself reports it, and any later 401 asks for a login.
        if (!controller.signal.aborted) {
          setPhase("unverified");
        }
      });
    return () => controller.abort();
  }, []);

  useEffect(
    () =>
      onSessionExpired(() => {
        setIsAuthRequired(true);
        setPhase((current) => {
          if (current === "open") return "expired";
          return current === "unverified" ? "login" : current;
        });
      }),
    [],
  );

  const signIn = useCallback(async (username: string, password: string): Promise<void> => {
    setIsSubmitting(true);
    setError(null);
    try {
      await login({ username, password });
      startNewSession();
      setPhase("open");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not sign in.");
    } finally {
      setIsSubmitting(false);
    }
  }, []);

  const signOut = useCallback(async (): Promise<void> => {
    setError(null);
    try {
      await logout();
    } catch {
      setError("Could not reach the server to sign out. This browser still has an open session.");
    }
    setPhase("login");
  }, []);

  return { phase, isAuthRequired, isSubmitting, error, signIn, signOut };
}
