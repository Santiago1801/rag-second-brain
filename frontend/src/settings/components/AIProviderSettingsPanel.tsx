import { useEffect, useState } from "react";

import type {
  AIProviderPreset,
  AIProviderType,
  AISettings,
  TestAIConnectionPayload,
  TestAIConnectionResult,
  UpdateAISettingsPayload,
} from "../../shared/types/settings";

export interface AIProviderSettingsPanelProps {
  settings: AISettings | null;
  isLoading: boolean;
  isSaving: boolean;
  isTesting: boolean;
  isResetting: boolean;
  error: string | null;
  successMessage: string | null;
  testResult: TestAIConnectionResult | null;
  onSave: (payload: UpdateAISettingsPayload) => Promise<boolean>;
  onReset: () => Promise<boolean>;
  onTestConnection: (payload: TestAIConnectionPayload) => Promise<TestAIConnectionResult | null>;
}

const PROVIDER_OPTIONS: ReadonlyArray<{ value: AIProviderType; label: string }> = [
  { value: "lmstudio", label: "LM Studio (Local)" },
  { value: "openai", label: "OpenAI" },
  { value: "nvidia", label: "NVIDIA NIM" },
];

export function AIProviderSettingsPanel({
  settings,
  isLoading,
  isSaving,
  isTesting,
  isResetting,
  error,
  successMessage,
  testResult,
  onSave,
  onReset,
  onTestConnection,
}: AIProviderSettingsPanelProps) {
  const [provider, setProvider] = useState<AIProviderType>("lmstudio");
  const [chatBaseUrl, setChatBaseUrl] = useState<string>("");
  const [chatApiKey, setChatApiKey] = useState<string>("");
  const [chatModel, setChatModel] = useState<string>("");

  const [embeddingProvider, setEmbeddingProvider] = useState<AIProviderType>("lmstudio");
  const [embeddingBaseUrl, setEmbeddingBaseUrl] = useState<string>("");
  const [embeddingApiKey, setEmbeddingApiKey] = useState<string>("");
  const [embeddingModel, setEmbeddingModel] = useState<string>("");
  const [embeddingDimensions, setEmbeddingDimensions] = useState<string>("768");

  useEffect(() => {
    if (!settings) return;
    setProvider(settings.provider);
    setChatBaseUrl(settings.chat_base_url);
    setChatApiKey("");
    setChatModel(settings.chat_model);
    setEmbeddingProvider(settings.embedding_provider);
    setEmbeddingBaseUrl(settings.embedding_base_url);
    setEmbeddingApiKey("");
    setEmbeddingModel(settings.embedding_model);
    setEmbeddingDimensions(String(settings.embedding_dimensions));
  }, [settings]);

  const handleApplyPreset = (preset: AIProviderPreset) => {
    setProvider(preset.provider);
    setChatBaseUrl(preset.chat_base_url);
    setChatModel(preset.chat_model);
    setEmbeddingProvider(preset.provider);
    setEmbeddingBaseUrl(preset.embedding_base_url);
    setEmbeddingModel(preset.embedding_model);
    setEmbeddingDimensions(String(preset.embedding_dimensions));
    if (!preset.requires_api_key) {
      setChatApiKey("lm-studio");
      setEmbeddingApiKey("lm-studio");
    } else {
      setChatApiKey("");
      setEmbeddingApiKey("");
    }
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const parsedDims = Number.parseInt(embeddingDimensions, 10);
    if (!Number.isFinite(parsedDims) || parsedDims <= 0) {
      return;
    }

    const ok = await onSave({
      provider,
      chat_base_url: chatBaseUrl.trim(),
      chat_api_key: chatApiKey.trim().length > 0 ? chatApiKey.trim() : null,
      chat_model: chatModel.trim(),
      embedding_provider: embeddingProvider,
      embedding_base_url: embeddingBaseUrl.trim(),
      embedding_api_key: embeddingApiKey.trim().length > 0 ? embeddingApiKey.trim() : null,
      embedding_model: embeddingModel.trim(),
      embedding_dimensions: parsedDims,
    });
    if (ok) {
      setChatApiKey("");
      setEmbeddingApiKey("");
    }
  };

  const handleTest = async () => {
    await onTestConnection({
      provider,
      base_url: chatBaseUrl.trim() || undefined,
      api_key: chatApiKey.trim() || undefined,
      model: chatModel.trim() || undefined,
    });
  };

  const parsedDimensions = Number.parseInt(embeddingDimensions, 10);
  const embeddingChanged =
    settings !== null &&
    (embeddingModel.trim() !== settings.embedding_model ||
      (Number.isFinite(parsedDimensions) && parsedDimensions !== settings.embedding_dimensions));

  return (
    <section className="panel settings-section">
      <header className="panel-header">
        <div>
          <h2>AI Provider Configuration</h2>
          <p className="muted">
            Switch between LM Studio, OpenAI, and NVIDIA NIM at runtime. Keys are stored only in{" "}
            <code>data/settings.json</code> (Git-ignored) and never exported in backups.
          </p>
        </div>
        {settings ? (
          <span
            className={`badge ${
              settings.source === "local_override" ? "badge-ok" : "badge-neutral"
            }`}
          >
            {settings.source === "local_override" ? "UI OVERRIDE" : ".ENV DEFAULT"}
          </span>
        ) : null}
      </header>

      {error ? (
        <div className="alert alert-error" role="alert">
          <strong>Configuration error:</strong> {error}
        </div>
      ) : null}

      {successMessage ? (
        <div className="alert alert-ok" role="status">
          {successMessage}
        </div>
      ) : null}

      {isLoading && !settings ? (
        <div className="card">
          <p className="muted">Loading AI provider configuration...</p>
        </div>
      ) : null}

      {settings ? (
        <form className="settings-form" onSubmit={(event) => void handleSubmit(event)}>
          <div className="card">
            <div className="card-header">
              <h3>Quick Presets</h3>
              <span className="muted settings-hint">Click a preset to fill endpoints &amp; models</span>
            </div>
            <div className="preset-grid">
              {settings.presets.map((preset) => (
                <button
                  key={preset.id}
                  type="button"
                  className="preset-btn"
                  onClick={() => handleApplyPreset(preset)}
                  disabled={isSaving || isResetting}
                  title={preset.notes}
                >
                  <span className="preset-btn-title">{preset.label}</span>
                  <span className="preset-btn-url">{preset.chat_base_url}</span>
                </button>
              ))}
            </div>
          </div>

          <div className="status-grid">
            <article className="card">
              <div className="card-header">
                <h3>Chat Model (RAG &amp; Learning)</h3>
                <span className="badge badge-neutral">DECOUPLED</span>
              </div>

              <div className="form-stack">
                <label className="field-group">
                  <span className="field-label">Chat Provider</span>
                  <select
                    className="text-input"
                    value={provider}
                    onChange={(event) => setProvider(event.target.value as AIProviderType)}
                    disabled={isSaving || isResetting}
                  >
                    {PROVIDER_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="field-group">
                  <span className="field-label">Chat Base URL</span>
                  <input
                    type="url"
                    className="text-input"
                    value={chatBaseUrl}
                    onChange={(event) => setChatBaseUrl(event.target.value)}
                    placeholder="http://host.docker.internal:1234/v1"
                    required
                    disabled={isSaving || isResetting}
                  />
                </label>

                <label className="field-group">
                  <span className="field-label">Chat Model ID</span>
                  <input
                    type="text"
                    className="text-input"
                    value={chatModel}
                    onChange={(event) => setChatModel(event.target.value)}
                    placeholder="local-model"
                    required
                    disabled={isSaving || isResetting}
                  />
                </label>

                <label className="field-group">
                  <span className="field-label">
                    Chat API Key{" "}
                    {settings.has_chat_api_key ? (
                      <span className="muted">
                        (stored: <code>{settings.chat_api_key_masked}</code>)
                      </span>
                    ) : null}
                  </span>
                  <input
                    type="password"
                    className="text-input"
                    value={chatApiKey}
                    onChange={(event) => setChatApiKey(event.target.value)}
                    placeholder={
                      settings.has_chat_api_key
                        ? "Leave blank to keep stored API key"
                        : "Enter API key (or 'lm-studio' for local)"
                    }
                    autoComplete="off"
                    disabled={isSaving || isResetting}
                  />
                </label>
              </div>
            </article>

            <article className="card">
              <div className="card-header">
                <h3>Embedding Model (Vectors &amp; Graph)</h3>
                <span className="badge badge-neutral">DECOUPLED</span>
              </div>

              <div className={`alert ${embeddingChanged ? "alert-warn" : "alert-info"}`}>
                <strong>Embedding Notice:</strong>{" "}
                {embeddingChanged
                  ? "You changed the embedding model or dimensions. After saving, click 'Reindex All' in Notes to rebuild pgvector vectors cleanly."
                  : "Changing the embedding model or vector dimensions requires running 'Reindex All' so stored pgvector chunks stay compatible."}
              </div>

              <div className="form-stack">
                <label className="field-group">
                  <span className="field-label">Embedding Provider</span>
                  <select
                    className="text-input"
                    value={embeddingProvider}
                    onChange={(event) =>
                      setEmbeddingProvider(event.target.value as AIProviderType)
                    }
                    disabled={isSaving || isResetting}
                  >
                    {PROVIDER_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="field-group">
                  <span className="field-label">Embedding Base URL</span>
                  <input
                    type="url"
                    className="text-input"
                    value={embeddingBaseUrl}
                    onChange={(event) => setEmbeddingBaseUrl(event.target.value)}
                    placeholder="http://host.docker.internal:1234/v1"
                    required
                    disabled={isSaving || isResetting}
                  />
                </label>

                <div className="field-row">
                  <label className="field-group">
                    <span className="field-label">Embedding Model ID</span>
                    <input
                      type="text"
                      className="text-input"
                      value={embeddingModel}
                      onChange={(event) => setEmbeddingModel(event.target.value)}
                      placeholder="text-embedding-nomic-embed-text-v1.5"
                      required
                      disabled={isSaving || isResetting}
                    />
                  </label>

                  <label className="field-group field-dims">
                    <span className="field-label">Dimensions</span>
                    <input
                      type="number"
                      min={1}
                      max={16384}
                      className="text-input"
                      value={embeddingDimensions}
                      onChange={(event) => setEmbeddingDimensions(event.target.value)}
                      required
                      disabled={isSaving || isResetting}
                    />
                  </label>
                </div>

                <label className="field-group">
                  <span className="field-label">
                    Embedding API Key{" "}
                    {settings.has_embedding_api_key ? (
                      <span className="muted">
                        (stored: <code>{settings.embedding_api_key_masked}</code>)
                      </span>
                    ) : null}
                  </span>
                  <input
                    type="password"
                    className="text-input"
                    value={embeddingApiKey}
                    onChange={(event) => setEmbeddingApiKey(event.target.value)}
                    placeholder={
                      settings.has_embedding_api_key
                        ? "Leave blank to keep stored API key"
                        : "Enter API key (or 'lm-studio' for local)"
                    }
                    autoComplete="off"
                    disabled={isSaving || isResetting}
                  />
                </label>
              </div>
            </article>
          </div>

          {testResult ? (
            <div
              className={`alert ${testResult.reachable ? "alert-ok" : "alert-error"}`}
              role="status"
            >
              <div className="test-result-header">
                <strong>
                  {testResult.reachable ? "Connection succeeded" : "Connection failed"} (
                  {testResult.provider} · <code>{testResult.base_url}</code>)
                </strong>
              </div>
              {testResult.detail ? <p className="test-result-detail">{testResult.detail}</p> : null}
              {testResult.available_models.length > 0 ? (
                <div className="discovered-models">
                  <span className="muted">
                    Discovered models (click to fill Chat Model):
                  </span>
                  <div className="discovered-model-chips">
                    {testResult.available_models.map((modelId) => (
                      <button
                        key={modelId}
                        type="button"
                        className="model-chip"
                        onClick={() => setChatModel(modelId)}
                        title={`Use "${modelId}" as Chat Model`}
                      >
                        {modelId}
                      </button>
                    ))}
                  </div>
                </div>
              ) : testResult.reachable ? (
                <p className="muted">Provider responded, but reported no loaded models.</p>
              ) : null}
            </div>
          ) : null}

          <div className="settings-actions">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => void handleTest()}
              disabled={isTesting || isSaving || isResetting}
            >
              {isTesting ? "Testing Connection..." : "Test Connection"}
            </button>

            <button
              type="submit"
              className="btn-primary"
              disabled={isSaving || isResetting || !Number.isFinite(parsedDimensions) || parsedDimensions <= 0}
            >
              {isSaving ? "Saving..." : "Save Configuration"}
            </button>

            <button
              type="button"
              className="btn-secondary"
              onClick={() => void onReset()}
              disabled={isResetting || isSaving || settings.source === "env_default"}
              title="Delete data/settings.json and revert to .env variables"
            >
              {isResetting ? "Resetting..." : "Reset to .env Defaults"}
            </button>
          </div>
        </form>
      ) : null}
    </section>
  );
}
