import { useEffect, useRef } from "react";

import type { ChatCitation } from "../../shared/types/rag";

interface SourcesPanelProps {
  citations: ReadonlyArray<ChatCitation>;
  highlightedIndex: number | null;
  onOpenDocument: (documentId: string) => void;
}

export function SourcesPanel({ citations, highlightedIndex, onOpenDocument }: SourcesPanelProps) {
  const highlightedRef = useRef<HTMLLIElement | null>(null);

  useEffect(() => {
    highlightedRef.current?.scrollIntoView({ block: "nearest" });
  }, [citations, highlightedIndex]);

  return (
    <aside className="sources-panel glass" aria-label="Sources of the selected answer">
      <h2 className="panel-title">Sources</h2>
      {citations.length === 0 ? (
        <p className="empty-state">The passages behind each answer appear here.</p>
      ) : (
        <ol className="sources-list">
          {citations.map((citation, index) => {
            const isHighlighted = index === highlightedIndex;
            return (
              <li
                key={`${citation.document_id}-${index}`}
                ref={isHighlighted ? highlightedRef : undefined}
                className={`source-card ${isHighlighted ? "source-card-highlighted" : ""}`}
              >
                <div className="source-card-top">
                  <span className="citation-number">{index + 1}</span>
                  <span className="list-row-text">
                    <strong>{citation.document_title}</strong>
                    {citation.section_title && (
                      <span className="list-row-meta">{citation.section_title}</span>
                    )}
                  </span>
                </div>
                <p className="source-excerpt">{citation.excerpt}</p>
                <span className="source-path muted">data/{citation.file_path}</span>
                <div className="source-card-footer">
                  <span className="muted" title="Reciprocal Rank Fusion (RRF) score">
                    RRF {citation.score.toFixed(4)}
                  </span>
                  <button
                    type="button"
                    className="link-btn"
                    onClick={() => onOpenDocument(citation.document_id)}
                  >
                    Open source
                  </button>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </aside>
  );
}
