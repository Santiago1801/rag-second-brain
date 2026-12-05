export type AIProviderType = "lmstudio" | "openai" | "nvidia";

export type AISettingsSource = "local_override" | "env_default";

export interface AIProviderPreset {
  id: string;
  label: string;
  provider: AIProviderType;
  chat_base_url: string;
  chat_model: string;
  embedding_base_url: string;
  embedding_model: string;
  embedding_dimensions: number;
  requires_api_key: boolean;
  notes: string;
}

export interface AISettings {
  source: AISettingsSource;
  provider: AIProviderType;
  chat_base_url: string;
  chat_model: string;
  chat_api_key_masked: string;
  has_chat_api_key: boolean;
  embedding_provider: AIProviderType;
  embedding_base_url: string;
  embedding_model: string;
  embedding_dimensions: number;
  embedding_api_key_masked: string;
  has_embedding_api_key: boolean;
  presets: AIProviderPreset[];
}

export interface UpdateAISettingsPayload {
  provider: AIProviderType;
  chat_base_url: string;
  chat_api_key?: string | null;
  chat_model: string;
  embedding_provider: AIProviderType;
  embedding_base_url: string;
  embedding_api_key?: string | null;
  embedding_model: string;
  embedding_dimensions: number;
}

export interface TestAIConnectionPayload {
  provider?: AIProviderType;
  base_url?: string;
  api_key?: string;
  model?: string;
}

export interface TestAIConnectionResult {
  reachable: boolean;
  provider: string;
  base_url: string;
  available_models: string[];
  detail: string | null;
}
