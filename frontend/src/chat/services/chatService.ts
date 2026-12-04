import { deleteRequest, getJson, postJson } from "../../shared/api/client";
import type {
  AskRagRequest,
  AskRagResponse,
  ConversationDetail,
  ConversationSummary,
} from "../../shared/types/rag";

export function askRag(
  payload: AskRagRequest,
  signal?: AbortSignal,
): Promise<AskRagResponse> {
  return postJson<AskRagResponse, AskRagRequest>("/api/v1/chat/ask", payload, signal);
}

export function listConversations(signal?: AbortSignal): Promise<ConversationSummary[]> {
  return getJson<ConversationSummary[]>("/api/v1/chat/conversations", signal);
}

export function getConversation(
  conversationId: string,
  signal?: AbortSignal,
): Promise<ConversationDetail> {
  return getJson<ConversationDetail>(
    `/api/v1/chat/conversations/${encodeURIComponent(conversationId)}`,
    signal,
  );
}

export function deleteConversation(conversationId: string): Promise<void> {
  return deleteRequest(`/api/v1/chat/conversations/${encodeURIComponent(conversationId)}`);
}
