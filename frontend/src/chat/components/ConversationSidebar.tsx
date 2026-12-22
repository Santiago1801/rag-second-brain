import { Icon } from "../../shared/components/Icon";
import type { ConversationSummary } from "../../shared/types/rag";

interface ConversationSidebarProps {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  isLoading: boolean;
  isSending: boolean;
  onSelectConversation: (conversationId: string) => void;
  onDeleteConversation: (conversationId: string) => void;
}

function describeScope(conversation: ConversationSummary): string {
  const documentCount = conversation.document_ids_filter.length;
  if (documentCount > 0) {
    return `${documentCount} ${documentCount === 1 ? "document" : "documents"}`;
  }
  return conversation.group_filter ?? "All notes";
}

export function ConversationSidebar({
  conversations,
  activeConversationId,
  isLoading,
  isSending,
  onSelectConversation,
  onDeleteConversation,
}: ConversationSidebarProps) {
  return (
    <aside className="chat-sidebar glass" aria-label="Chat conversations">
      <h2 className="panel-title">Conversations</h2>
      <div className="conversation-list">
        {conversations.length === 0 ? (
          <p className="empty-state">
            {isLoading ? "Loading conversations..." : "Your conversations appear here."}
          </p>
        ) : (
          conversations.map((conversation) => {
            const isActive = conversation.id === activeConversationId;
            return (
              <div key={conversation.id} className="conversation-item">
                <button
                  type="button"
                  className={`list-row ${isActive ? "list-row-active" : ""}`}
                  aria-current={isActive ? "true" : undefined}
                  onClick={() => onSelectConversation(conversation.id)}
                >
                  <span className="list-row-text">
                    <span className="list-row-title">{conversation.title}</span>
                    <span className="list-row-meta">{describeScope(conversation)}</span>
                  </span>
                </button>
                <button
                  type="button"
                  className="icon-btn conversation-delete-btn"
                  aria-label={`Delete conversation ${conversation.title}`}
                  title="Delete conversation"
                  disabled={isSending}
                  onClick={() => onDeleteConversation(conversation.id)}
                >
                  <Icon name="close" size={16} />
                </button>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
