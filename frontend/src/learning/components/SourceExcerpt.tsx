interface SourceExcerptProps {
  excerpt: string | null;
  documentId: string | null;
  linkLabel: string;
  onOpenDocument: (documentId: string) => void;
}

export function SourceExcerpt({
  excerpt,
  documentId,
  linkLabel,
  onOpenDocument,
}: SourceExcerptProps) {
  if (!excerpt && !documentId) {
    return null;
  }
  return (
    <div className="source-excerpt-box">
      {excerpt && <blockquote>{excerpt}</blockquote>}
      {documentId && (
        <button type="button" className="link-btn" onClick={() => onOpenDocument(documentId)}>
          {linkLabel}
        </button>
      )}
    </div>
  );
}
