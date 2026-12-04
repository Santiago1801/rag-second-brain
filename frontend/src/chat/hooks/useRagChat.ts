import { useCallback, useEffect, useState } from "react";

import { listNotes } from "../../notes/services/notesService";
import type { Note } from "../../shared/types/note";
import type { ChatMessage, ConversationSummary } from "../../shared/types/rag";
import {
  askRag,
  deleteConversation,
  getConversation,
  listConversations,
} from "../services/chatService";

export type ChatScopeMode = "all" | "group" | "documents";

export interface RagChatState {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  messages: ChatMessage[];
  availableNotes: Note[];
  availableGroups: string[];
  scopeMode: ChatScopeMode;
  selectedGroup: string;
  selectedDocumentIds: string[];
  isLoadingConversations: boolean;
  isLoadingMessages: boolean;
  isSending: boolean;
  error: string | null;
  startNewConversation: () => void;
  selectConversation: (conversationId: string) => Promise<void>;
  removeConversation: (conversationId: string) => Promise<void>;
  setScopeMode: (mode: ChatScopeMode) => void;
  setSelectedGroup: (group: string) => void;
  toggleDocumentId: (documentId: string) => void;
  sendQuestion: (question: string) => Promise<void>;
  dismissError: () => void;
}

export function useRagChat(): RagChatState {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [availableNotes, setAvailableNotes] = useState<Note[]>([]);
  const [availableGroups, setAvailableGroups] = useState<string[]>([]);

  const [scopeMode, setScopeModeState] = useState<ChatScopeMode>("all");
  const [selectedGroup, setSelectedGroup] = useState<string>("");
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<string[]>([]);

  const [isLoadingConversations, setIsLoadingConversations] = useState<boolean>(true);
  const [isLoadingMessages, setIsLoadingMessages] = useState<boolean>(false);
  const [isSending, setIsSending] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setIsLoadingConversations(true);

    Promise.all([
      listConversations(controller.signal),
      listNotes(undefined, controller.signal),
    ])
      .then(([convList, notesResp]) => {
        setConversations(convList);
        setAvailableNotes(notesResp.items);
        setAvailableGroups(notesResp.groups);
        if (notesResp.groups.length > 0) {
          setSelectedGroup((current) => current || notesResp.groups[0]);
        }
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        const message = err instanceof Error ? err.message : "Failed to load RAG chat workspace.";
        setError(message);
      })
      .finally(() => {
        setIsLoadingConversations(false);
      });

    return () => controller.abort();
  }, []);

  const startNewConversation = useCallback(() => {
    setActiveConversationId(null);
    setMessages([]);
    setError(null);
  }, []);

  const selectConversation = useCallback(async (conversationId: string) => {
    setIsLoadingMessages(true);
    setError(null);
    try {
      const detail = await getConversation(conversationId);
      setActiveConversationId(detail.conversation.id);
      setMessages(detail.messages);

      if (detail.conversation.document_ids_filter.length > 0) {
        setScopeModeState("documents");
        setSelectedDocumentIds(detail.conversation.document_ids_filter);
      } else if (detail.conversation.group_filter) {
        setScopeModeState("group");
        setSelectedGroup(detail.conversation.group_filter);
        setSelectedDocumentIds([]);
      } else {
        setScopeModeState("all");
        setSelectedDocumentIds([]);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to load conversation.";
      setError(message);
    } finally {
      setIsLoadingMessages(false);
    }
  }, []);

  const removeConversation = useCallback(
    async (conversationId: string) => {
      setError(null);
      try {
        await deleteConversation(conversationId);
        setConversations((prev) => prev.filter((item) => item.id !== conversationId));
        if (activeConversationId === conversationId) {
          setActiveConversationId(null);
          setMessages([]);
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : "Failed to delete conversation.";
        setError(message);
      }
    },
    [activeConversationId],
  );

  const setScopeMode = useCallback((mode: ChatScopeMode) => {
    setScopeModeState(mode);
  }, []);

  const toggleDocumentId = useCallback((documentId: string) => {
    setSelectedDocumentIds((prev) =>
      prev.includes(documentId)
        ? prev.filter((id) => id !== documentId)
        : [...prev, documentId],
    );
  }, []);

  const sendQuestion = useCallback(
    async (question: string) => {
      const cleaned = question.trim();
      if (!cleaned || isSending) {
        return;
      }

      if (scopeMode === "group" && !selectedGroup.trim()) {
        setError("Select a group before sending a group-scoped question.");
        return;
      }
      if (scopeMode === "documents" && selectedDocumentIds.length === 0) {
        setError("Select at least one document for document-scoped search.");
        return;
      }

      setIsSending(true);
      setError(null);

      try {
        const response = await askRag({
          question: cleaned,
          conversation_id: activeConversationId,
          group_name: scopeMode === "group" ? selectedGroup : null,
          document_ids: scopeMode === "documents" ? selectedDocumentIds : null,
        });

        setActiveConversationId(response.conversation.id);
        setMessages((prev) => [...prev, response.user_message, response.assistant_message]);
        setConversations((prev) => {
          const filtered = prev.filter((item) => item.id !== response.conversation.id);
          return [response.conversation, ...filtered];
        });
      } catch (err) {
        const message = err instanceof Error ? err.message : "Failed to generate RAG answer.";
        setError(message);
      } finally {
        setIsSending(false);
      }
    },
    [activeConversationId, isSending, scopeMode, selectedDocumentIds, selectedGroup],
  );

  const dismissError = useCallback(() => {
    setError(null);
  }, []);

  return {
    conversations,
    activeConversationId,
    messages,
    availableNotes,
    availableGroups,
    scopeMode,
    selectedGroup,
    selectedDocumentIds,
    isLoadingConversations,
    isLoadingMessages,
    isSending,
    error,
    startNewConversation,
    selectConversation,
    removeConversation,
    setScopeMode,
    setSelectedGroup,
    toggleDocumentId,
    sendQuestion,
    dismissError,
  };
}
