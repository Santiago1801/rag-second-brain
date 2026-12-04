export interface DatabaseHealth {
  connected: boolean;
  pgvector_enabled: boolean;
  detail: string | null;
}

export interface SystemHealth {
  status: "ok" | "degraded";
  service: string;
  database: DatabaseHealth;
  ai_provider: string;
  chat_model: string;
  embedding_model: string;
  embedding_dimensions: number;
}

export interface AIProviderHealth {
  provider: string;
  base_url: string;
  chat_model: string;
  embedding_model: string;
  embedding_dimensions: number;
  reachable: boolean;
  available_models: string[];
  detail: string | null;
}
