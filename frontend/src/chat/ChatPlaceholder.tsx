export function ChatPlaceholder() {
  return (
    <section className="panel">
      <h1>RAG Chat</h1>
      <p className="muted">
        Phase 1 (upcoming iteration): Hybrid retrieval (<code>pgvector</code> +{" "}
        <code>tsvector</code>) chat with verifiable citations linked to source notes.
      </p>
    </section>
  );
}
