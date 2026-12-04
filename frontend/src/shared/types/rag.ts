import type { Note } from "./note";

export interface IndexDocumentResponse {
  document_id: string;
  chunks_indexed: number;
  embedding_model: string;
  embedding_dimensions: number;
}

export interface ImportDocumentResponse {
  document: Note;
  chunks_indexed: number;
  embedding_model: string | null;
  embedding_dimensions: number | null;
  indexing_warning: string | null;
}

export interface ReindexDocumentItem {
  document_id: string;
  title: string;
  status: string;
  chunks_indexed: number;
  error: string | null;
}

export interface ReindexAllResponse {
  total_documents: number;
  indexed_documents: number;
  failed_documents: number;
  total_chunks: number;
  embedding_model: string;
  embedding_dimensions: number;
  results: ReindexDocumentItem[];
}

export type ChatRole = "user" | "assistant";

export interface ChatCitation {
  document_id: string;
  document_title: string;
  file_path: string;
  section_title: string;
  excerpt: string;
  score: number;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: ChatRole;
  content: string;
  citations: ChatCitation[];
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  group_filter: string | null;
  document_ids_filter: string[];
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail {
  conversation: ConversationSummary;
  messages: ChatMessage[];
}

export interface AskRagRequest {
  question: string;
  conversation_id?: string | null;
  group_name?: string | null;
  document_ids?: string[] | null;
  top_k?: number;
}

export interface AskRagResponse {
  conversation: ConversationSummary;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
}
