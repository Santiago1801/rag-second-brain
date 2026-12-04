import type { ConversationSummary } from "../../shared/types/rag";

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  isLoading: boolean;
  isSending: boolean;
  onNewConversation: () => void;
  onSelectConversation: (conversationId: string) => void;
  onDeleteConversation: (conversationId: string) => void;
}

function describeScope(conversation: ConversationSummary): string {
  if (conversation.document_ids_filter.length > 0) {
    const count = conversation.document_ids_filter.length;
    return `${count} ${count === 1 ? "doc" : "docs"}`;
  }
  if (conversation.group_filter) {
    return conversation.group_filter;
  }
  return "All notes";
}

export function ConversationSidebar({
  conversations,
  activeConversationId,
  isLoading,
  isSending,
  onNewConversation,
  onSelectConversation,
  onDeleteConversation,
}: ConversationSidebarProps) {
  return (
    <aside className="chat-sidebar" aria-label="Chat conversations">
      <div className="notes-sidebar-header">
        <div>
          <h2>RAG Chat</h2>
          <p className="muted notes-count">
            {conversations.length} {conversations.length === 1 ? "thread" : "threads"}
          </p>
        </div>
        <button
          type="button"
          className="btn-primary btn-compact"
          disabled={isSending}
          onClick={onNewConversation}
        >
          + New Chat
        </button>
      </div>

      <div className="conversation-list">
        {isLoading && conversations.length === 0 ? (
          <p className="muted notes-empty-state">Loading conversations...</p>
        ) : conversations.length === 0 ? (
          <p className="muted notes-empty-state">
            No conversations yet. Ask a question about your indexed notes to start a thread.
          </p>
        ) : (
          conversations.map((conversation) => {
            const isActive = conversation.id === activeConversationId;
            return (
              <div
                key={conversation.id}
                className={`conversation-item ${isActive ? "conversation-item-active" : ""}`}
              >
                <button
                  type="button"
                  className="conversation-select-btn"
                  onClick={() => onSelectConversation(conversation.id)}
                >
                  <span className="conversation-title">{conversation.title}</span>
                  <span className="group-chip">{describeScope(conversation)}</span>
                </button>
                <button
                  type="button"
                  className="conversation-delete-btn"
                  aria-label={`Delete conversation ${conversation.title}`}
                  title="Delete conversation"
                  disabled={isSending}
                  onClick={() => onDeleteConversation(conversation.id)}
                >
                  x
                </button>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
