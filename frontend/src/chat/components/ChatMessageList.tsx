import { useEffect, useRef } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

import type { ChatMessage } from "../../shared/types/rag";
import { citesAnySource, getCitationIndex, remarkCitations } from "../utils/citations";

interface ChatMessageListProps {
  messages: ChatMessage[];
  isLoading: boolean;
  isSending: boolean;
  activeMessageId: string | null;
  onSelectSources: (messageId: string, citationIndex: number | null) => void;
}

const REMARK_PLUGINS = [remarkGfm, remarkCitations];

interface AssistantMessageProps {
  message: ChatMessage;
  isActive: boolean;
  onSelectSources: (messageId: string, citationIndex: number | null) => void;
}

function AssistantMessage({ message, isActive, onSelectSources }: AssistantMessageProps) {
  const sourceCount = message.citations.length;
  return (
    <article className="chat-bubble chat-bubble-assistant glass" aria-label="Answer">
      <div className="md-preview">
        <Markdown
          remarkPlugins={REMARK_PLUGINS}
          components={{
            a: ({ href, children }) => {
              const citationIndex = getCitationIndex(href);
              if (citationIndex === null) {
                return (
                  <a href={href} target="_blank" rel="noreferrer">
                    {children}
                  </a>
                );
              }
              const citation = message.citations[citationIndex];
              if (!citation) {
                return <>[{children}]</>;
              }
              return (
                <button
                  type="button"
                  className="citation-number citation-inline"
                  title={citation.document_title}
                  aria-label={`Source ${citationIndex + 1}: ${citation.document_title}`}
                  onClick={() => onSelectSources(message.id, citationIndex)}
                >
                  {children}
                </button>
              );
            },
          }}
        >
          {message.content}
        </Markdown>
      </div>
      {!citesAnySource(message.content, sourceCount) && (
        <p className="uncited-notice text-warn">
          This answer cites no source. Check it against your notes.
        </p>
      )}
      {sourceCount > 0 && !isActive && (
        <button
          type="button"
          className="link-btn"
          onClick={() => onSelectSources(message.id, null)}
        >
          Show {sourceCount} {sourceCount === 1 ? "source" : "sources"}
        </button>
      )}
    </article>
  );
}

export function ChatMessageList({
  messages,
  isLoading,
  isSending,
  activeMessageId,
  onSelectSources,
}: ChatMessageListProps) {
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages, isSending]);

  if (isLoading) {
    return (
      <div className="chat-messages chat-messages-empty" role="status">
        <p className="muted">Loading conversation...</p>
      </div>
    );
  }

  if (messages.length === 0 && !isSending) {
    return (
      <div className="chat-messages chat-messages-empty">
        <h1>Ask your notes</h1>
        <p className="muted">
          Answers use only your indexed notes and cite every passage. Notes marked as pending are
          not searched yet.
        </p>
      </div>
    );
  }

  return (
    <div className="chat-messages" role="log" aria-live="polite">
      {messages.map((message) =>
        message.role === "user" ? (
          <article key={message.id} className="chat-bubble chat-bubble-user" aria-label="You">
            {message.content}
          </article>
        ) : (
          <AssistantMessage
            key={message.id}
            message={message}
            isActive={message.id === activeMessageId}
            onSelectSources={onSelectSources}
          />
        ),
      )}
      {isSending && (
        <div className="chat-bubble chat-bubble-assistant glass muted">Searching your notes...</div>
      )}
      <div ref={endRef} />
    </div>
  );
}
