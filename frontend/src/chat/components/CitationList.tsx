import { useState } from "react";

import type { ChatCitation } from "../../shared/types/rag";

interface CitationListProps {
  citations: ChatCitation[];
  onOpenDocument: (documentId: string) => void;
}

export function CitationList({ citations, onOpenDocument }: CitationListProps) {
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);

  if (citations.length === 0) {
    return null;
  }

  return (
    <div className="citation-list" aria-label="Retrieved source citations">
      <div className="citation-list-header">
        <span className="field-label">Sources ({citations.length})</span>
      </div>
      <div className="citation-cards">
        {citations.map((citation, index) => {
          const isExpanded = expandedIndex === index;
          return (
            <div key={`${citation.document_id}-${index}`} className="citation-card">
              <div className="citation-card-top">
                <button
                  type="button"
                  className="citation-toggle-btn"
                  onClick={() => setExpandedIndex(isExpanded ? null : index)}
                  aria-expanded={isExpanded}
                >
                  <span className="citation-number">[{index + 1}]</span>
                  <span className="citation-title">{citation.document_title}</span>
                  {citation.section_title && (
                    <span className="citation-section">· {citation.section_title}</span>
                  )}
                </button>
                <div className="citation-card-actions">
                  <span className="citation-score" title="Reciprocal Rank Fusion (RRF) score">
                    RRF {citation.score.toFixed(4)}
                  </span>
                  <button
                    type="button"
                    className="btn-secondary btn-xs"
                    onClick={() => onOpenDocument(citation.document_id)}
                  >
                    Open Source
                  </button>
                </div>
              </div>

              {isExpanded && (
                <div className="citation-excerpt-box">
                  <code className="file-path-badge">data/{citation.file_path}</code>
                  <p className="citation-excerpt">{citation.excerpt}</p>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
