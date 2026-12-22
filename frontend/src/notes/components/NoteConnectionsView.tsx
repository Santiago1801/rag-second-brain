import { Suspense, lazy } from "react";

import { AskBar } from "../../shared/components/AskBar";
import type { Note } from "../../shared/types/note";
import { useNoteNeighborhood } from "../hooks/useNoteNeighborhood";
import { LinkedNotes } from "./LinkedNotes";
import { MarkdownPreview, type WikilinkNavigation } from "./MarkdownPreview";

const NeuralGraphCanvas = lazy(() =>
  import("../../graph/components/NeuralGraphCanvas").then((m) => ({
    default: m.NeuralGraphCanvas,
  })),
);

interface NoteConnectionsViewProps {
  note: Note;
  groupColors: Readonly<Record<string, string>>;
  wikilinks: WikilinkNavigation;
  onOpenNote: (noteId: string) => void;
  onAsk: (question: string) => void;
  onEdit: () => void;
}

export function NoteConnectionsView({
  note,
  groupColors,
  wikilinks,
  onOpenNote,
  onAsk,
  onEdit,
}: NoteConnectionsViewProps) {
  const { neighborhood, isLoading, error } = useNoteNeighborhood(note.id);
  const loadingMessage = (
    <p className="empty-state" role="status">
      Loading connections...
    </p>
  );

  return (
    <>
      <section className="connections-stage" aria-label={`Connections of ${note.title}`}>
        {error ? (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        ) : isLoading || !neighborhood ? (
          loadingMessage
        ) : (
          <Suspense fallback={loadingMessage}>
            <NeuralGraphCanvas
              nodes={neighborhood.nodes}
              edges={neighborhood.edges}
              groupColors={groupColors}
              selectedNodeId={note.id}
              onSelectNode={(nodeId) => {
                if (nodeId && nodeId !== note.id) {
                  onOpenNote(nodeId);
                }
              }}
            />
          </Suspense>
        )}
        {neighborhood && neighborhood.nodes.length <= 1 && (
          <p className="empty-state connections-hint">
            No connections yet. Link another note with <code>[[Title]]</code> or a shared tag.
          </p>
        )}
        <AskBar label="Ask your notes" placeholder="Ask your notes" onAsk={onAsk} />
      </section>

      <article className="note-reader glass">
        <button type="button" className="btn-light note-reader-edit" onClick={onEdit}>
          Edit note
        </button>
        <h1 className="note-reader-title">{note.title}</h1>
        <p className="muted note-reader-meta">
          {[note.group_name, ...note.tags.map((tag) => `#${tag}`), note.indexing_status].join(
            " · ",
          )}
        </p>
        <MarkdownPreview content={note.content} wikilinks={wikilinks} />
        <LinkedNotes targets={note.wikilinks} wikilinks={wikilinks} />
      </article>
    </>
  );
}
