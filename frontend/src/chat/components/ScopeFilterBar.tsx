import type { Note } from "../../shared/types/note";
import type { ChatScopeMode } from "../hooks/useRagChat";

interface ScopeFilterBarProps {
  scopeMode: ChatScopeMode;
  selectedGroup: string;
  selectedDocumentIds: string[];
  availableGroups: string[];
  availableNotes: Note[];
  disabled: boolean;
  onChangeScopeMode: (mode: ChatScopeMode) => void;
  onChangeGroup: (group: string) => void;
  onToggleDocument: (documentId: string) => void;
}

export function ScopeFilterBar({
  scopeMode,
  selectedGroup,
  selectedDocumentIds,
  availableGroups,
  availableNotes,
  disabled,
  onChangeScopeMode,
  onChangeGroup,
  onToggleDocument,
}: ScopeFilterBarProps) {
  const indexedCount = availableNotes.filter((n) => n.indexing_status === "indexed").length;

  return (
    <div className="scope-filter-bar" role="region" aria-label="Retrieval scope">
      <div className="scope-filter-top">
        <div className="scope-mode-group" role="group" aria-label="Search scope mode">
          <span className="field-label">Scope</span>
          <button
            type="button"
            className={`filter-pill ${scopeMode === "all" ? "filter-pill-active" : ""}`}
            disabled={disabled}
            onClick={() => onChangeScopeMode("all")}
          >
            All Knowledge Base
          </button>
          <button
            type="button"
            className={`filter-pill ${scopeMode === "group" ? "filter-pill-active" : ""}`}
            disabled={disabled || availableGroups.length === 0}
            onClick={() => onChangeScopeMode("group")}
          >
            By Group
          </button>
          <button
            type="button"
            className={`filter-pill ${scopeMode === "documents" ? "filter-pill-active" : ""}`}
            disabled={disabled || availableNotes.length === 0}
            onClick={() => onChangeScopeMode("documents")}
          >
            Specific Documents ({selectedDocumentIds.length})
          </button>
        </div>

        <span className="muted scope-index-summary">
          {indexedCount}/{availableNotes.length} indexed
        </span>
      </div>

      {scopeMode === "group" && availableGroups.length > 0 && (
        <div className="scope-detail-row">
          <label className="scope-select-label">
            <span className="muted">Group:</span>
            <select
              className="text-input scope-select"
              value={selectedGroup}
              disabled={disabled}
              onChange={(event) => onChangeGroup(event.target.value)}
            >
              {availableGroups.map((group) => (
                <option key={group} value={group}>
                  {group}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}

      {scopeMode === "documents" && (
        <div className="scope-doc-pills" role="group" aria-label="Select documents">
          {availableNotes.map((note) => {
            const isSelected = selectedDocumentIds.includes(note.id);
            return (
              <button
                key={note.id}
                type="button"
                className={`filter-pill ${isSelected ? "filter-pill-active" : ""}`}
                disabled={disabled}
                onClick={() => onToggleDocument(note.id)}
                title={`${note.group_name} · ${note.indexing_status}`}
              >
                {note.title}
                {note.indexing_status !== "indexed" ? ` (${note.indexing_status})` : ""}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
