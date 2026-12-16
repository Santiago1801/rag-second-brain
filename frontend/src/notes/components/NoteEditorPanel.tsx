import { useEffect, useRef, useState } from "react";

import type { GroupCategory } from "../../shared/types/group";
import type { IndexingStatus, Note } from "../../shared/types/note";
import type { NoteDraft } from "../hooks/useNotes";
import { applyMarkdownSnippet, type MarkdownAction } from "../utils/markdownInsert";
import { GroupSelector } from "./GroupSelector";
import { MarkdownPreview } from "./MarkdownPreview";
import { type EditorViewMode, MarkdownToolbar } from "./MarkdownToolbar";
import { TagSelector, type TagSelectorHandle } from "./TagSelector";

interface NoteEditorPanelProps {
  activeNote: Note | null;
  isNewDraft: boolean;
  draft: NoteDraft;
  availableGroups: string[];
  groupCatalog: GroupCategory[];
  availableTags: string[];
  isDirty: boolean;
  isSaving: boolean;
  isDeleting: boolean;
  isIndexing: boolean;
  error: string | null;
  feedback: string | null;
  onUpdateDraft: (patch: Partial<NoteDraft>) => void;
  onManageGroups?: () => void;
  onRegisterTag: (tag: string) => void;
  onSave: (overrides?: { tags?: string[] }) => Promise<void>;
  onIndex: () => Promise<void>;
  onDelete: () => Promise<void>;
  onDismissBanner: () => void;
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

export function NoteEditorPanel({
  activeNote,
  isNewDraft,
  draft,
  availableGroups,
  groupCatalog,
  availableTags,
  isDirty,
  isSaving,
  isDeleting,
  isIndexing,
  error,
  feedback,
  onUpdateDraft,
  onManageGroups,
  onRegisterTag,
  onSave,
  onIndex,
  onDelete,
  onDismissBanner,
}: NoteEditorPanelProps) {
  const [viewMode, setViewMode] = useState<EditorViewMode>("split");
  const [confirmDelete, setConfirmDelete] = useState<boolean>(false);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const tagSelectorRef = useRef<TagSelectorHandle | null>(null);

  useEffect(() => {
    setConfirmDelete(false);
  }, [activeNote?.id, isNewDraft]);

  const handleInsertSnippet = (action: MarkdownAction) => {
    const textarea = textareaRef.current;
    const selectionStart = textarea?.selectionStart ?? draft.content.length;
    const selectionEnd = textarea?.selectionEnd ?? draft.content.length;

    const result = applyMarkdownSnippet(draft.content, selectionStart, selectionEnd, action);
    onUpdateDraft({ content: result.nextValue });

    requestAnimationFrame(() => {
      const target = textareaRef.current;
      if (target) {
        target.focus();
        target.setSelectionRange(result.nextSelectionStart, result.nextSelectionEnd);
      }
    });
  };

  const busy = isSaving || isDeleting || isIndexing;
  const canSave = !busy && draft.title.trim().length > 0;

  const triggerSave = () => {
    const flushedTags = tagSelectorRef.current?.flushPendingTag() ?? undefined;
    void onSave(flushedTags ? { tags: flushedTags } : undefined);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      if (!busy && draft.title.trim().length > 0) {
        triggerSave();
      }
    }
  };

  const showEditor = viewMode === "edit" || viewMode === "split";
  const showPreview = viewMode === "preview" || viewMode === "split";

  return (
    <section className="note-editor-panel" onKeyDown={handleKeyDown}>
      {error && (
        <div className="alert alert-error alert-dismissible" role="alert">
          <span>{error}</span>
          <button
            type="button"
            className="alert-close"
            onClick={onDismissBanner}
            aria-label="Dismiss error"
          >
            x
          </button>
        </div>
      )}

      {feedback && (
        <div className="alert alert-success alert-dismissible" role="status">
          <span>{feedback}</span>
          <button
            type="button"
            className="alert-close"
            onClick={onDismissBanner}
            aria-label="Dismiss message"
          >
            x
          </button>
        </div>
      )}

      <div className="editor-top-bar">
        <div className="editor-status-row">
          {activeNote && !isNewDraft ? (
            <>
              <span className={statusClassName(activeNote.indexing_status)}>
                {activeNote.indexing_status}
              </span>
              {activeNote.source_type === "import" && (
                <span className="badge badge-neutral">imported</span>
              )}
              <code className="file-path-badge">data/{activeNote.file_path}</code>
            </>
          ) : (
            <span className="badge badge-neutral">New draft</span>
          )}
          {isDirty && <span className="dirty-indicator">Unsaved changes</span>}
        </div>

        <div className="editor-actions">
          {activeNote && !isNewDraft && (
            <button
              type="button"
              className="btn-secondary"
              disabled={busy || isDirty}
              title={
                isDirty
                  ? "Save your edits before indexing this document"
                  : "Chunk and generate pgvector embeddings for this document"
              }
              onClick={() => void onIndex()}
            >
              {isIndexing
                ? "Indexing..."
                : activeNote.indexing_status === "indexed"
                  ? "Re-index Note"
                  : "Index Note"}
            </button>
          )}
          {activeNote && !isNewDraft && !confirmDelete && (
            <button
              type="button"
              className="btn-danger-outline"
              disabled={busy}
              onClick={() => setConfirmDelete(true)}
            >
              Delete
            </button>
          )}
          {activeNote && !isNewDraft && confirmDelete && (
            <div className="delete-confirm-group">
              <span className="muted delete-confirm-label">Delete file?</span>
              <button
                type="button"
                className="btn-danger"
                disabled={isDeleting}
                onClick={() => void onDelete()}
              >
                {isDeleting ? "Deleting..." : "Confirm"}
              </button>
              <button
                type="button"
                className="btn-secondary"
                disabled={isDeleting}
                onClick={() => setConfirmDelete(false)}
              >
                Cancel
              </button>
            </div>
          )}
          <button
            type="button"
            className="btn-primary"
            disabled={!canSave}
            onClick={triggerSave}
          >
            {isSaving ? "Saving..." : isNewDraft ? "Create Note" : "Save Note"}
          </button>
        </div>
      </div>

      <div className="editor-metadata-grid">
        <label className="field-group field-title">
          <span className="field-label">Title</span>
          <input
            type="text"
            className="text-input text-input-title"
            placeholder="e.g., Hybrid Search with pgvector and tsvector"
            value={draft.title}
            onChange={(event) => onUpdateDraft({ title: event.target.value })}
          />
        </label>

        <div className="field-group">
          <span className="field-label">Group</span>
          <GroupSelector
            value={draft.groupName}
            availableGroups={availableGroups}
            groupCatalog={groupCatalog}
            disabled={busy}
            ariaLabel="Note category"
            onChange={(groupName) => onUpdateDraft({ groupName })}
            onManageGroups={onManageGroups}
          />
        </div>

        <div className="field-group field-tags">
          <span className="field-label">Tags</span>
          <TagSelector
            ref={tagSelectorRef}
            selectedTags={draft.tags}
            availableTags={availableTags}
            disabled={busy}
            onChange={(nextTags) => onUpdateDraft({ tags: nextTags })}
            onCreateTag={onRegisterTag}
          />
        </div>
      </div>

      {activeNote && !isNewDraft && activeNote.wikilinks.length > 0 && (
        <div className="wikilinks-bar">
          <span className="muted">Linked notes:</span>
          {activeNote.wikilinks.map((link) => (
            <span key={link} className="wikilink-chip">
              [[{link}]]
            </span>
          ))}
        </div>
      )}

      <MarkdownToolbar
        viewMode={viewMode}
        onChangeViewMode={setViewMode}
        onInsert={handleInsertSnippet}
        disabled={busy}
      />

      <div className={`editor-panes editor-panes-${viewMode}`}>
        {showEditor && (
          <div className="editor-pane">
            <textarea
              ref={textareaRef}
              className="md-textarea"
              aria-label="Markdown content editor"
              placeholder="Write your Markdown note here... (Ctrl+S to save)"
              value={draft.content}
              onChange={(event) => onUpdateDraft({ content: event.target.value })}
            />
          </div>
        )}
        {showPreview && (
          <div className="preview-pane">
            <MarkdownPreview content={draft.content} />
          </div>
        )}
      </div>
    </section>
  );
}
