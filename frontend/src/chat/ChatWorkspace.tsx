import { ChatComposer } from "./components/ChatComposer";
import { ChatMessageList } from "./components/ChatMessageList";
import { ConversationSidebar } from "./components/ConversationSidebar";
import { ScopeFilterBar } from "./components/ScopeFilterBar";
import { useRagChat } from "./hooks/useRagChat";

interface ChatWorkspaceProps {
  onOpenDocument: (documentId: string) => void;
}

export function ChatWorkspace({ onOpenDocument }: ChatWorkspaceProps) {
  const state = useRagChat();

  return (
    <div className="chat-workspace">
      <ConversationSidebar
        conversations={state.conversations}
        activeConversationId={state.activeConversationId}
        isLoading={state.isLoadingConversations}
        isSending={state.isSending}
        onNewConversation={state.startNewConversation}
        onSelectConversation={(id) => void state.selectConversation(id)}
        onDeleteConversation={(id) => void state.removeConversation(id)}
      />

      <section className="chat-main">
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

        {state.error && (
          <div className="alert alert-error alert-dismissible chat-error-banner" role="alert">
            <span>{state.error}</span>
            <button
              type="button"
              className="alert-close"
              onClick={state.dismissError}
              aria-label="Dismiss error"
            >
              x
            </button>
          </div>
        )}

        <ChatMessageList
          messages={state.messages}
          isLoading={state.isLoadingMessages}
          isSending={state.isSending}
          onOpenDocument={onOpenDocument}
        />

        <ChatComposer disabled={state.isSending} onSend={state.sendQuestion} />
      </section>
    </div>
  );
}
