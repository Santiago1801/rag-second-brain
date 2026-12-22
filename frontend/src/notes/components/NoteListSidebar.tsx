import { useMemo, useRef, useState } from "react";

import type { GroupCategory } from "../../shared/types/group";
import type { Note } from "../../shared/types/note";
import { DEFAULT_GROUP_NAME } from "../utils/metadataHelpers";
import { GroupSelector } from "./GroupSelector";

const DEFAULT_DOT_COLOR = "#8a8d98";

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
  onImportFile: (file: File, groupName: string) => Promise<void>;
  onReindexAll: () => Promise<void>;
}

function describeNote(note: Note): string {
  const details = [note.group_name];
  if (note.source_type === "import") {
    details.push("Import");
  }
  if (note.indexing_status !== "indexed") {
    details.push(note.indexing_status === "failed" ? "Index failed" : "Pending");
  }
  return details.join(" · ");
}

function matchesSearch(note: Note, search: string): boolean {
  const query = search.trim().toLowerCase();
  if (query.length === 0) {
    return true;
  }
  return [note.title, note.group_name, ...note.tags].some((value) =>
    value.toLowerCase().includes(query),
  );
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
  onImportFile,
  onReindexAll,
}: NoteListSidebarProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [importGroup, setImportGroup] = useState<string | null>(null);

  const [search, setSearch] = useState<string>("");
  const visibleNotes = useMemo(
    () => notes.filter((note) => matchesSearch(note, search)),
    [notes, search],
  );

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
    <aside className="notes-sidebar glass" aria-label="Notes list and group filters">
      <div className="notes-sidebar-header">
        <h2 className="panel-title">Knowledge Base</h2>
        <span className="muted" aria-label={`${notes.length} documents`}>
          {notes.length}
        </span>
      </div>

      <input
        type="search"
        className="text-input text-input-search"
        placeholder="Search"
        aria-label="Search notes by title, group or tag"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />

      <select
        className="text-input text-input-search"
        aria-label="Filter notes by category"
        value={selectedGroup ?? ""}
        onChange={(event) => onSelectGroup(event.target.value || null)}
      >
        <option value="">All groups</option>
        {groups.map((group) => (
          <option key={group} value={group}>
            {group}
          </option>
        ))}
      </select>

      <div className="note-list">
        {isNewDraft && (
          <div className="list-row list-row-active">
            <span className="group-color-dot note-list-dot-draft" />
            <span className="list-row-text">
              <span className="list-row-title">Untitled draft</span>
              <span className="list-row-meta">Not saved yet</span>
            </span>
          </div>
        )}

        {isLoading && notes.length === 0 ? (
          <p className="empty-state">Loading notes...</p>
        ) : notes.length === 0 ? (
          <p className="empty-state">
            No notes here yet. Create one or import a .md, .txt, .pdf or .docx file.
          </p>
        ) : visibleNotes.length === 0 ? (
          <p className="empty-state">No notes match your search.</p>
        ) : (
          visibleNotes.map((note) => {
            const isSelected = !isNewDraft && activeNoteId === note.id;
            return (
              <button
                key={note.id}
                type="button"
                className={`list-row ${isSelected ? "list-row-active" : ""}`}
                aria-current={isSelected ? "true" : undefined}
                title={note.tags.map((tag) => `#${tag}`).join(" ") || undefined}
                onClick={() => onSelectNote(note)}
              >
                <span
                  className="group-color-dot"
                  style={{
                    backgroundColor:
                      colorByGroupLower.get(note.group_name.toLowerCase()) ?? DEFAULT_DOT_COLOR,
                  }}
                  aria-hidden="true"
                />
                <span className="list-row-text">
                  <span className="list-row-title">{note.title}</span>
                  <span className="list-row-meta">{describeNote(note)}</span>
                </span>
              </button>
            );
          })
        )}
      </div>

      <div className="import-box">
        <span className="field-label">Import into</span>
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
        <input
          ref={fileInputRef}
          type="file"
          accept=".md,.txt,.pdf,.docx"
          className="visually-hidden"
          tabIndex={-1}
          aria-hidden="true"
          onChange={(event) => void handleFileSelected(event)}
        />
        <div className="import-box-actions">
          <button
            type="button"
            className="btn-secondary btn-compact"
            disabled={isImporting || isReindexing}
            title="Import a .md, .txt, .pdf or .docx file"
            onClick={() => fileInputRef.current?.click()}
          >
            {isImporting ? "Importing..." : "Import file"}
          </button>
          <button
            type="button"
            className="btn-secondary btn-compact"
            disabled={isReindexing || isImporting || notes.length === 0}
            onClick={() => void onReindexAll()}
            title="Rebuild the vector and full-text index across all documents"
          >
            {isReindexing ? "Reindexing..." : "Reindex all"}
          </button>
        </div>
      </div>
    </aside>
  );
}
