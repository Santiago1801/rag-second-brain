import { useEffect, useMemo, useRef, useState } from "react";

import { Icon } from "../../shared/components/Icon";
import type { GroupCategory } from "../../shared/types/group";
import type { Note } from "../../shared/types/note";
import { DEFAULT_GROUP_NAME } from "../utils/metadataHelpers";
import { buildNoteFolders, noteFolderKey } from "../utils/noteFolders";
import { GroupSelector } from "./GroupSelector";
import { NoteListItem } from "./NoteListItem";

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
  isBusy: boolean;
  onSelectGroup: (group: string | null) => void;
  onManageGroups?: () => void;
  onSelectNote: (note: Note) => void;
  onDeleteNote: (note: Note) => Promise<void>;
  onImportFile: (file: File, groupName: string) => Promise<void>;
  onReindexAll: () => Promise<void>;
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
  isBusy,
  onSelectGroup,
  onManageGroups,
  onSelectNote,
  onDeleteNote,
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

  const folders = useMemo(() => buildNoteFolders(visibleNotes, groups), [visibleNotes, groups]);
  const [openFolders, setOpenFolders] = useState<ReadonlySet<string>>(new Set());
  const isSearching = search.trim().length > 0;

  const activeGroup = notes.find((note) => note.id === activeNoteId)?.group_name;
  const activeFolderKey = activeGroup === undefined ? null : noteFolderKey(activeGroup);

  // Reveal the open note, for example after a wikilink jump or a category change.
  useEffect(() => {
    if (activeFolderKey !== null) {
      setOpenFolders((current) => new Set(current).add(activeFolderKey));
    }
  }, [activeFolderKey, activeNoteId]);

  const toggleFolder = (key: string) => {
    setOpenFolders((current) => {
      const next = new Set(current);
      if (!next.delete(key)) {
        next.add(key);
      }
      return next;
    });
  };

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
          folders.map((folder) => {
            const isOpen = isSearching || openFolders.has(folder.key);
            return (
              <section key={folder.key} className="note-folder" aria-label={folder.name}>
                <button
                  type="button"
                  className="note-folder-toggle"
                  aria-expanded={isOpen}
                  disabled={isSearching}
                  onClick={() => toggleFolder(folder.key)}
                >
                  <span
                    className={`note-folder-chevron ${isOpen ? "note-folder-chevron-open" : ""}`}
                  >
                    <Icon name="chevron-right" size={14} />
                  </span>
                  <span
                    className="group-color-dot"
                    style={{
                      backgroundColor: colorByGroupLower.get(folder.key) ?? DEFAULT_DOT_COLOR,
                    }}
                    aria-hidden="true"
                  />
                  <span className="note-folder-name">{folder.name}</span>
                  <span className="muted">{folder.notes.length}</span>
                </button>
                {isOpen && (
                  <div className="note-folder-items">
                    {folder.notes.map((note) => (
                      <NoteListItem
                        key={note.id}
                        note={note}
                        isSelected={!isNewDraft && activeNoteId === note.id}
                        disabled={isBusy || isImporting || isReindexing}
                        onSelect={onSelectNote}
                        onDelete={onDeleteNote}
                      />
                    ))}
                  </div>
                )}
              </section>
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
