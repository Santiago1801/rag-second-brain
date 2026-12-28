import { SegmentedControl } from "../../shared/components/SegmentedControl";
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

  const selectedCount = selectedDocumentIds.length;

  return (
    <div className="scope-filter-bar" role="region" aria-label="Retrieval scope">
      <div className="scope-filter-top">
        <SegmentedControl<ChatScopeMode>
          label="Search scope"
          value={scopeMode}
          disabled={disabled}
          onChange={onChangeScopeMode}
          options={[
            { value: "all", label: "All notes" },
            { value: "group", label: "By group", disabled: availableGroups.length === 0 },
            {
              value: "documents",
              label:
                selectedCount > 0
                  ? `Specific documents (${selectedCount})`
                  : "Specific documents",
              disabled: availableNotes.length === 0,
            },
          ]}
        />
        <span className="muted scope-index-summary">
          {indexedCount} of {availableNotes.length} indexed
        </span>
      </div>

      {scopeMode === "group" && availableGroups.length > 0 && (
        <select
          className="text-input scope-select"
          aria-label="Group to search"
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
      )}

      {scopeMode === "documents" && (
        <div className="pill-row pill-row-scroll" role="group" aria-label="Select documents">
          {availableNotes.map((note) => {
            const isSelected = selectedDocumentIds.includes(note.id);
            return (
              <button
                key={note.id}
                type="button"
                className={`filter-pill ${isSelected ? "filter-pill-active" : ""}`}
                aria-pressed={isSelected}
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
