import { useState } from "react";

import { Icon } from "../../shared/components/Icon";
import type { Note } from "../../shared/types/note";

interface NoteListItemProps {
  note: Note;
  isSelected: boolean;
  disabled: boolean;
  onSelect: (note: Note) => void;
  onDelete: (note: Note) => Promise<void>;
}

function describeNote(note: Note): string {
  const details: string[] = [];
  if (note.source_type === "import") {
    details.push("Import");
  }
  if (note.indexing_status !== "indexed") {
    details.push(note.indexing_status === "failed" ? "Index failed" : "Pending");
  }
  return details.join(" · ");
}

export function NoteListItem({
  note,
  isSelected,
  disabled,
  onSelect,
  onDelete,
}: NoteListItemProps) {
  const [confirmDelete, setConfirmDelete] = useState<boolean>(false);
  const meta = describeNote(note);

  const handleDelete = async () => {
    await onDelete(note);
    setConfirmDelete(false);
  };

  if (confirmDelete) {
    return (
      <div className="note-item-confirm" role="group" aria-label={`Delete "${note.title}"?`}>
        <span className="list-row-title">Delete "{note.title}"?</span>
        <div className="note-item-confirm-actions">
          <button
            type="button"
            className="btn-danger btn-compact"
            disabled={disabled}
            onClick={() => void handleDelete()}
          >
            Delete
          </button>
          <button
            type="button"
            className="btn-secondary btn-compact"
            autoFocus
            disabled={disabled}
            onClick={() => setConfirmDelete(false)}
          >
            Cancel
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="note-item">
      <button
        type="button"
        className={`list-row ${isSelected ? "list-row-active" : ""}`}
        aria-current={isSelected ? "true" : undefined}
        title={note.tags.map((tag) => `#${tag}`).join(" ") || undefined}
        onClick={() => onSelect(note)}
      >
        <span className="list-row-text">
          <span className="list-row-title">{note.title}</span>
          {meta && <span className="list-row-meta">{meta}</span>}
        </span>
      </button>
      <button
        type="button"
        className="icon-btn note-item-delete"
        aria-label={`Delete "${note.title}"`}
        title="Delete note"
        disabled={disabled}
        onClick={() => setConfirmDelete(true)}
      >
        <Icon name="trash" size={16} />
      </button>
    </div>
  );
}
