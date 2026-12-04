import type { IndexingStatus, Note } from "../../shared/types/note";

interface NoteListSidebarProps {
  notes: Note[];
  groups: string[];
  selectedGroup: string | null;
  activeNoteId: string | null;
  isNewDraft: boolean;
  isLoading: boolean;
  onSelectGroup: (group: string | null) => void;
  onSelectNote: (note: Note) => void;
  onCreateNew: () => void;
}

function statusClassName(status: IndexingStatus): string {
  switch (status) {
    case "indexed":
      return "badge badge-ok";
    case "failed":
      return "badge badge-error";
    case "pending":
    default:
      return "badge badge-warn";
  }
}

export function NoteListSidebar({
  notes,
  groups,
  selectedGroup,
  activeNoteId,
  isNewDraft,
  isLoading,
  onSelectGroup,
  onSelectNote,
  onCreateNew,
}: NoteListSidebarProps) {
  return (
    <aside className="notes-sidebar" aria-label="Notes list and group filters">
      <div className="notes-sidebar-header">
        <div>
          <h2>Notes</h2>
          <p className="muted notes-count">
            {notes.length} {notes.length === 1 ? "note" : "notes"}
          </p>
        </div>
        <button type="button" className="btn-primary btn-compact" onClick={onCreateNew}>
          + New Note
        </button>
      </div>

      <div className="group-filter-bar" role="group" aria-label="Filter notes by group">
        <button
          type="button"
          className={`filter-pill ${selectedGroup === null ? "filter-pill-active" : ""}`}
          onClick={() => onSelectGroup(null)}
        >
          All
        </button>
        {groups.map((group) => (
          <button
            key={group}
            type="button"
            className={`filter-pill ${selectedGroup === group ? "filter-pill-active" : ""}`}
            onClick={() => onSelectGroup(group)}
          >
            {group}
          </button>
        ))}
      </div>

      <div className="note-list">
        {isNewDraft && (
          <div className="note-list-item note-list-item-active note-list-draft">
            <div className="note-list-item-top">
              <span className="note-list-title">Untitled Draft</span>
              <span className="badge badge-neutral">draft</span>
            </div>
            <p className="muted note-list-meta">Unsaved local Markdown note</p>
          </div>
        )}

        {isLoading && notes.length === 0 ? (
          <p className="muted notes-empty-state">Loading notes...</p>
        ) : notes.length === 0 ? (
          <p className="muted notes-empty-state">
            No saved notes in this view yet. Write your first note on the right and click Save.
          </p>
        ) : (
          notes.map((note) => {
            const isSelected = !isNewDraft && activeNoteId === note.id;
            return (
              <button
                key={note.id}
                type="button"
                className={`note-list-item ${isSelected ? "note-list-item-active" : ""}`}
                onClick={() => onSelectNote(note)}
              >
                <div className="note-list-item-top">
                  <span className="note-list-title">{note.title}</span>
                  <span className={statusClassName(note.indexing_status)}>
                    {note.indexing_status}
                  </span>
                </div>
                <div className="note-list-item-bottom">
                  <span className="group-chip">{note.group_name}</span>
                  {note.tags.length > 0 && (
                    <span className="muted note-list-tags">
                      {note.tags.slice(0, 2).map((t) => `#${t}`).join(" ")}
                      {note.tags.length > 2 ? ` +${note.tags.length - 2}` : ""}
                    </span>
                  )}
                </div>
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
}
