import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { HeaderAction } from "../shared/components/AppShell";
import { AskBar } from "../shared/components/AskBar";
import { Banner } from "../shared/components/Banner";
import { ChatMessageList } from "./components/ChatMessageList";
import { ConversationSidebar } from "./components/ConversationSidebar";
import { ScopeFilterBar } from "./components/ScopeFilterBar";
import { SourcesPanel } from "./components/SourcesPanel";
import { useRagChat } from "./hooks/useRagChat";
import { findLastCitedMessage } from "./utils/citations";

interface ChatWorkspaceProps {
  onOpenDocument: (documentId: string) => void;
  /** Question asked from another workspace, sent once the chat is ready. */
  pendingQuestion: string | null;
  onPendingQuestionConsumed: () => void;
}

interface SourceSelection {
  messageId: string;
  citationIndex: number | null;
}

export function ChatWorkspace({
  onOpenDocument,
  pendingQuestion,
  onPendingQuestionConsumed,
}: ChatWorkspaceProps) {
  const state = useRagChat();
  const { isLoadingConversations, messages, sendQuestion } = state;
  const [selection, setSelection] = useState<SourceSelection | null>(null);
  const sentQuestionRef = useRef<string | null>(null);

  useEffect(() => {
    if (!pendingQuestion || isLoadingConversations || sentQuestionRef.current === pendingQuestion) {
      return;
    }
    sentQuestionRef.current = pendingQuestion;
    onPendingQuestionConsumed();
    void sendQuestion(pendingQuestion);
  }, [isLoadingConversations, onPendingQuestionConsumed, pendingQuestion, sendQuestion]);

  // A new answer takes over the panel; until then the selected one stays.
  useEffect(() => {
    setSelection(null);
  }, [messages]);

  const activeMessage = useMemo(
    () =>
      messages.find((message) => message.id === selection?.messageId) ??
      findLastCitedMessage(messages),
    [messages, selection],
  );

  const handleSelectSources = useCallback((messageId: string, citationIndex: number | null) => {
    setSelection({ messageId, citationIndex });
  }, []);

  return (
    <div className="chat-workspace workspace-fill">
      <HeaderAction>
        <button
          type="button"
          className="btn-primary"
          disabled={state.isSending}
          onClick={state.startNewConversation}
        >
          New chat
        </button>
      </HeaderAction>

      <ConversationSidebar
        conversations={state.conversations}
        activeConversationId={state.activeConversationId}
        isLoading={isLoadingConversations}
        isSending={state.isSending}
        onSelectConversation={(id) => void state.selectConversation(id)}
        onDeleteConversation={(id) => void state.removeConversation(id)}
      />

      <section className="chat-main" aria-label="Conversation">
        <ScopeFilterBar
          scopeMode={state.scopeMode}
          selectedGroup={state.selectedGroup}
          selectedDocumentIds={state.selectedDocumentIds}
          availableGroups={state.availableGroups}
          availableNotes={state.availableNotes}
          disabled={state.isSending}
          onChangeScopeMode={state.setScopeMode}
          onChangeGroup={state.setSelectedGroup}
          onToggleDocument={state.toggleDocumentId}
        />

        <Banner kind="error" message={state.error} onDismiss={state.dismissError} />

        <ChatMessageList
          messages={messages}
          isLoading={state.isLoadingMessages}
          isSending={state.isSending}
          activeMessageId={activeMessage?.id ?? null}
          onSelectSources={handleSelectSources}
        />

        <AskBar
          label="Ask a question over your indexed notes"
          placeholder="Ask a question over your notes"
          isBusy={state.isSending}
          onAsk={(question) => void sendQuestion(question)}
        />
      </section>

      <SourcesPanel
        citations={activeMessage?.citations ?? []}
        highlightedIndex={selection?.citationIndex ?? null}
        onOpenDocument={onOpenDocument}
      />
    </div>
  );
}
