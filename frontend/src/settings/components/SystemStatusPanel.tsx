import type { AIProviderHealth, SystemHealth } from "../../shared/types/health";

export interface SystemStatusPanelProps {
  apiBaseUrl: string;
  systemHealth: SystemHealth | null;
  aiHealth: AIProviderHealth | null;
  isLoading: boolean;
  error: string | null;
  lastCheckedAt: string | null;
  onRefresh: () => void;
}

function StatusBadge({ ok, label }: { ok: boolean; label: string }) {
  return <span className={`badge ${ok ? "badge-ok" : "badge-warn"}`}>{label}</span>;
}

export function SystemStatusPanel({
  apiBaseUrl,
  systemHealth,
  aiHealth,
  isLoading,
  error,
  lastCheckedAt,
  onRefresh,
}: SystemStatusPanelProps) {
  return (
    <section className="panel">
      <header className="panel-header">
        <div>
          <h1>Settings &amp; System Status</h1>
          <p className="muted">
            Backend endpoint: <code>{apiBaseUrl}</code>
            {lastCheckedAt ? ` · Last checked at ${lastCheckedAt}` : ""}
          </p>
        </div>
        <button type="button" className="btn-primary" onClick={onRefresh} disabled={isLoading}>
          {isLoading ? "Checking..." : "Refresh Status"}
        </button>
      </header>

      {error ? (
        <div className="alert alert-error" role="alert">
          <strong>Backend unreachable:</strong> {error}
        </div>
      ) : null}

      <div className="status-grid">
        <article className="card">
          <div className="card-header">
            <h2>Backend &amp; PostgreSQL</h2>
            {systemHealth ? (
              <StatusBadge
                ok={systemHealth.status === "ok"}
                label={systemHealth.status.toUpperCase()}
              />
            ) : (
              <StatusBadge ok={false} label={isLoading ? "CHECKING" : "OFFLINE"} />
            )}
          </div>

          {systemHealth ? (
            <dl className="kv-list">
              <div>
                <dt>Service</dt>
                <dd>{systemHealth.service}</dd>
              </div>
              <div>
                <dt>Database Connected</dt>
                <dd>{systemHealth.database.connected ? "Yes" : "No"}</dd>
              </div>
              <div>
                <dt>pgvector Extension</dt>
                <dd>{systemHealth.database.pgvector_enabled ? "Enabled" : "Not enabled"}</dd>
              </div>
              {systemHealth.database.detail ? (
                <div>
                  <dt>Detail</dt>
                  <dd className="muted">{systemHealth.database.detail}</dd>
                </div>
              ) : null}
            </dl>
          ) : (
            <p className="muted">
              Start the FastAPI backend and PostgreSQL container to inspect database health.
            </p>
          )}
        </article>

        <article className="card">
          <div className="card-header">
            <h2>AI Provider (Chat &amp; Embeddings)</h2>
            {aiHealth ? (
              <StatusBadge
                ok={aiHealth.reachable}
                label={aiHealth.reachable ? "REACHABLE" : "UNREACHABLE"}
              />
            ) : (
              <StatusBadge ok={false} label={isLoading ? "CHECKING" : "OFFLINE"} />
            )}
          </div>

          {aiHealth ? (
            <dl className="kv-list">
              <div>
                <dt>Provider</dt>
                <dd>{aiHealth.provider}</dd>
              </div>
              <div>
                <dt>Base URL</dt>
                <dd>
                  <code>{aiHealth.base_url}</code>
                </dd>
              </div>
              <div>
                <dt>Chat Model</dt>
                <dd>
                  <code>{aiHealth.chat_model}</code>
                </dd>
              </div>
              <div>
                <dt>Embedding Model</dt>
                <dd>
                  <code>
                    {aiHealth.embedding_model} ({aiHealth.embedding_dimensions}d)
                  </code>
                </dd>
              </div>
              <div>
                <dt>Discovered Models</dt>
                <dd>
                  {aiHealth.available_models.length > 0
                    ? aiHealth.available_models.join(", ")
                    : "None reported"}
                </dd>
              </div>
              {aiHealth.detail ? (
                <div>
                  <dt>Detail</dt>
                  <dd className="muted">{aiHealth.detail}</dd>
                </div>
              ) : null}
            </dl>
          ) : (
            <p className="muted">
              Configure LM Studio, OpenAI, or NVIDIA NIM via environment variables and refresh.
            </p>
          )}
        </article>
      </div>
    </section>
  );
}
