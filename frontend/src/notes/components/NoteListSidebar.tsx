import { useRef, useState } from "react";

import type { IndexingStatus, Note } from "../../shared/types/note";

interface NoteListSidebarProps {
  notes: Note[];
  groups: string[];
  selectedGroup: string | null;
  activeNoteId: string | null;
  isNewDraft: boolean;
  isLoading: boolean;
  isImporting: boolean;
  isReindexing: boolean;
  onSelectGroup: (group: string | null) => void;
  onSelectNote: (note: Note) => void;
  onCreateNew: () => void;
  onImportFile: (file: File, groupName: string) => Promise<void>;
  onReindexAll: () => Promise<void>;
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
  isImporting,
  isReindexing,
  onSelectGroup,
  onSelectNote,
  onCreateNew,
  onImportFile,
  onReindexAll,
}: NoteListSidebarProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [importGroup, setImportGroup] = useState<string>("");

  const handleFileSelected = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) {
      return;
    }
    const targetGroup = importGroup.trim() || selectedGroup || "General";
    await onImportFile(file, targetGroup);
  };

  return (
    <aside className="notes-sidebar" aria-label="Notes list and group filters">
      <div className="notes-sidebar-header">
        <div>
          <h2>Knowledge Base</h2>
          <p className="muted notes-count">
            {notes.length} {notes.length === 1 ? "document" : "documents"}
          </p>
        </div>
        <button type="button" className="btn-primary btn-compact" onClick={onCreateNew}>
          + New Note
        </button>
      </div>

      <div className="import-box">
        <div className="import-box-row">
          <input
            type="text"
            className="text-input import-group-input"
            list="import-groups-datalist"
            placeholder={`Group (${selectedGroup ?? "General"})`}
            aria-label="Import destination group"
            value={importGroup}
            onChange={(event) => setImportGroup(event.target.value)}
            disabled={isImporting}
          />
          <datalist id="import-groups-datalist">
            {groups.map((group) => (
              <option key={group} value={group} />
            ))}
          </datalist>
        </div>

        <div className="import-box-actions">
          <input
            ref={fileInputRef}
            type="file"
            accept=".md,.txt,.pdf,.docx"
            className="visually-hidden"
            onChange={(event) => void handleFileSelected(event)}
          />
          <button
            type="button"
            className="btn-secondary btn-compact"
            disabled={isImporting || isReindexing}
            onClick={() => fileInputRef.current?.click()}
          >
            {isImporting ? "Importing..." : "Import .md / .txt / .pdf / .docx"}
          </button>
          <button
            type="button"
            className="btn-secondary btn-compact"
            disabled={isReindexing || isImporting || notes.length === 0}
            onClick={() => void onReindexAll()}
            title="Rebuild vector and full-text index across all documents"
          >
            {isReindexing ? "Reindexing..." : "Reindex All"}
          </button>
        </div>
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
          <p className="muted notes-empty-state">Loading documents...</p>
        ) : notes.length === 0 ? (
          <p className="muted notes-empty-state">
            No documents in this view yet. Create a note or import a .md, .txt, .pdf, or .docx file.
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
                  <div className="note-list-chips">
                    <span className="group-chip">{note.group_name}</span>
                    {note.source_type === "import" && (
                      <span className="source-chip">import</span>
                    )}
                  </div>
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
