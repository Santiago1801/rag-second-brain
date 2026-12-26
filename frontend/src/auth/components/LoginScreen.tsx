import { useState, type FormEvent } from "react";

import { StarField } from "../../shared/components/StarField";

interface LoginScreenProps {
  isSessionExpired: boolean;
  isSubmitting: boolean;
  error: string | null;
  onSubmit: (username: string, password: string) => void;
}

export function LoginScreen({
  isSessionExpired,
  isSubmitting,
  error,
  onSubmit,
}: LoginScreenProps) {
  const [username, setUsername] = useState<string>("");
  const [password, setPassword] = useState<string>("");

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSubmit(username, password);
  };

  return (
    <>
      <StarField />
      <main className="login-screen">
        <form className="login-card glass" onSubmit={handleSubmit}>
          <div>
            <h1 className="panel-title">Second Brain</h1>
            <p className="muted">
              {isSessionExpired
                ? "Your session expired. Sign in to continue where you left off."
                : "Sign in to continue."}
            </p>
          </div>
          {error ? (
            <div className="alert alert-error" role="alert">
              {error}
            </div>
          ) : null}
          <label className="field-group">
            <span className="field-label">Username</span>
            <input
              className="text-input"
              autoComplete="username"
              autoCapitalize="none"
              autoFocus
              required
              value={username}
              onChange={(event) => setUsername(event.target.value)}
            />
          </label>
          <label className="field-group">
            <span className="field-label">Password</span>
            <input
              className="text-input"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          <button type="submit" className="btn-primary" disabled={isSubmitting}>
            {isSubmitting ? "Signing in..." : "Sign in"}
          </button>
        </form>
      </main>
    </>
  );
}
