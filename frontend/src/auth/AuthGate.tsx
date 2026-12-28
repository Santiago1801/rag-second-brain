import type { ReactNode } from "react";

import { LoginScreen } from "./components/LoginScreen";
import { useAuth } from "./hooks/useAuth";

interface AuthGateProps {
  /** Receives the sign-out action, or undefined when authentication is disabled. */
  children: (onSignOut: (() => void) | undefined) => ReactNode;
}

export function AuthGate({ children }: AuthGateProps) {
  const auth = useAuth();

  if (auth.phase === "checking") {
    return null;
  }

  const isSessionExpired = auth.phase === "expired";
  const needsLogin = isSessionExpired || auth.phase === "login";
  return (
    <>
      {needsLogin && (
        <LoginScreen
          isSessionExpired={isSessionExpired}
          isSubmitting={auth.isSubmitting}
          error={auth.error}
          onSubmit={(username, password) => void auth.signIn(username, password)}
        />
      )}
      {/* An expired session only hides the app, so unsaved edits survive the new login. */}
      {auth.phase !== "login" && (
        <div hidden={isSessionExpired}>
          {children(auth.isAuthRequired ? () => void auth.signOut() : undefined)}
        </div>
      )}
    </>
  );
}
