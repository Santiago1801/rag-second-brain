type ExpiredListener = () => void;

const listeners = new Set<ExpiredListener>();
let currentSession = 0;

/** Identifies the session a request belongs to. The token itself lives in an HttpOnly cookie. */
export function getSessionId(): number {
  return currentSession;
}

export function startNewSession(): void {
  currentSession += 1;
}

/** Handles a 401. Ignored when a newer login happened after the request was sent. */
export function reportRejectedSession(sessionId: number): void {
  if (sessionId === currentSession) {
    listeners.forEach((listener) => listener());
  }
}

export function onSessionExpired(listener: ExpiredListener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
