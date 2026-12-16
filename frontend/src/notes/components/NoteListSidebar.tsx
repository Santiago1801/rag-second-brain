import { useMemo, useRef, useState } from "react";

import type { GroupCategory } from "../../shared/types/group";
import type { IndexingStatus, Note } from "../../shared/types/note";
import { DEFAULT_GROUP_NAME } from "../utils/metadataHelpers";
import { GroupSelector } from "./GroupSelector";

interface NoteListSidebarProps {
  notes: Note[];
  groups: string[];
  groupCatalog: GroupCategory[];
  selectedGroup: string | null;
  activeNoteId: string | null;
  isNewDraft: boolean;
  isLoading: boolean;
  isImporting: boolean;
  isReindexing: boolean;
  onSelectGroup: (group: string | null) => void;
  onManageGroups?: () => void;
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
  groupCatalog,
  selectedGroup,
  activeNoteId,
  isNewDraft,
  isLoading,
  isImporting,
  isReindexing,
  onSelectGroup,
  onManageGroups,
  onSelectNote,
  onCreateNew,
  onImportFile,
  onReindexAll,
}: NoteListSidebarProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [importGroup, setImportGroup] = useState<string | null>(null);

  const colorByGroupLower = useMemo(() => {
    const map = new Map<string, string>();
    for (const item of groupCatalog) {
      if (item.color) {
        map.set(item.name.toLowerCase(), item.color);
      }
    }
    return map;
  }, [groupCatalog]);

  const resolvedImportGroup = importGroup ?? selectedGroup ?? DEFAULT_GROUP_NAME;

  const handleFileSelected = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) {
      return;
    }
    await onImportFile(file, resolvedImportGroup);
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
          <GroupSelector
            value={resolvedImportGroup}
            availableGroups={groups}
            groupCatalog={groupCatalog}
            disabled={isImporting}
            compact
            placeholder={`Group (${selectedGroup ?? DEFAULT_GROUP_NAME})`}
            ariaLabel="Import destination category"
            onChange={(group) => setImportGroup(group)}
            onManageGroups={onManageGroups}
          />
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

      <div className="group-filter-bar" role="group" aria-label="Filter notes by category">
        <button
          type="button"
          className={`filter-pill ${selectedGroup === null ? "filter-pill-active" : ""}`}
          onClick={() => onSelectGroup(null)}
        >
          All
        </button>
        {groups.map((group) => {
          const groupColor = colorByGroupLower.get(group.toLowerCase());
          return (
            <button
              key={group}
              type="button"
              className={`filter-pill ${selectedGroup === group ? "filter-pill-active" : ""}`}
              onClick={() => onSelectGroup(group)}
            >
              {groupColor ? (
                <span
                  className="group-color-dot group-color-dot-xs"
                  style={{ backgroundColor: groupColor }}
                  aria-hidden="true"
                />
              ) : null}
              <span>{group}</span>
            </button>
          );
        })}
        {onManageGroups ? (
          <button
            type="button"
            className="filter-pill filter-pill-add"
            onClick={onManageGroups}
            title="Configure categories in Settings"
            aria-label="Manage categories in Settings"
          >
            Manage
          </button>
        ) : null}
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
            const noteGroupColor = colorByGroupLower.get(note.group_name.toLowerCase());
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
                    <span className="group-chip">
                      {noteGroupColor ? (
                        <span
                          className="group-color-dot group-color-dot-xs"
                          style={{ backgroundColor: noteGroupColor }}
                          aria-hidden="true"
                        />
                      ) : null}
                      {note.group_name}
                    </span>
                    {note.source_type === "import" && (
                      <span className="source-chip">import</span>
                    )}
                  </div>
                  {note.tags.length > 0 && (
                    <div className="note-list-tags" aria-label="Note tags">
                      {note.tags.slice(0, 3).map((tag) => (
                        <span key={tag} className="note-tag-badge">
                          #{tag}
                        </span>
                      ))}
                      {note.tags.length > 3 && (
                        <span className="note-tag-badge note-tag-badge-more">
                          +{note.tags.length - 3}
                        </span>
                      )}
                    </div>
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
