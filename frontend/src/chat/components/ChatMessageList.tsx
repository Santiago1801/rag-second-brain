import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

import type { ChatMessage } from "../../shared/types/rag";
import { CitationList } from "./CitationList";

interface ChatMessageListProps {
  messages: ChatMessage[];
  isLoading: boolean;
  isSending: boolean;
  onOpenDocument: (documentId: string) => void;
}

export function ChatMessageList({
  messages,
  isLoading,
  isSending,
  onOpenDocument,
}: ChatMessageListProps) {
  if (isLoading) {
    return (
      <div className="chat-messages chat-messages-empty">
        <p className="muted">Loading conversation history...</p>
      </div>
    );
  }

  if (messages.length === 0 && !isSending) {
    return (
      <div className="chat-messages chat-messages-empty">
        <div className="chat-empty-card">
          <h3>Ask your Second Brain</h3>
          <p className="muted">
            Questions run hybrid search (pgvector cosine similarity + PostgreSQL tsvector fused
            with Reciprocal Rank Fusion) and cite every source passage inline.
          </p>
          <p className="muted">
            Tip: make sure at least one note or imported PDF has status <code>indexed</code> in
            the Notes workspace.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="chat-messages" role="log" aria-live="polite">
      {messages.map((message) => (
        <article
          key={message.id}
          className={`chat-bubble ${
            message.role === "user" ? "chat-bubble-user" : "chat-bubble-assistant"
          }`}
        >
          <div className="chat-bubble-meta">
            <span className="chat-bubble-role">
              {message.role === "user" ? "You" : "Second Brain"}
            </span>
          </div>

          <div className="chat-bubble-content md-preview-inline">
            {message.role === "assistant" ? (
              <Markdown remarkPlugins={[remarkGfm]}>{message.content}</Markdown>
            ) : (
              <p className="chat-user-text">{message.content}</p>
            )}
          </div>

          {message.role === "assistant" && message.citations.length > 0 && (
            <CitationList citations={message.citations} onOpenDocument={onOpenDocument} />
          )}
        </article>
      ))}

      {isSending && (
        <div className="chat-bubble chat-bubble-assistant chat-bubble-loading">
          <span className="muted">Searching indexed chunks and generating cited answer...</span>
        </div>
      )}
    </div>
  );
}
