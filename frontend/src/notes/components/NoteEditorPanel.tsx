import { useEffect, useRef, useState } from "react";

import { Banner } from "../../shared/components/Banner";
import type { GroupCategory } from "../../shared/types/group";
import type { Note } from "../../shared/types/note";
import { useNoteExport } from "../hooks/useNoteExport";
import type { NoteDraft } from "../hooks/useNotes";
import { applyMarkdownSnippet, type MarkdownAction } from "../utils/markdownInsert";
import { ExportMenu } from "./ExportMenu";
import { GroupSelector } from "./GroupSelector";
import { LinkedNotes } from "./LinkedNotes";
import { MarkdownPreview, type WikilinkNavigation } from "./MarkdownPreview";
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
  onChangeCategory: (groupName: string) => Promise<void>;
  onManageGroups?: () => void;
  onRegisterTag: (tag: string) => void;
  onSave: (overrides?: { tags?: string[] }) => Promise<void>;
  onIndex: () => Promise<void>;
  onDelete: (note: Note) => Promise<void>;
  onDismissBanner: () => void;
  wikilinks: WikilinkNavigation;
  onShowConnections: () => void;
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
  onChangeCategory,
  onManageGroups,
  onRegisterTag,
  onSave,
  onIndex,
  onDelete,
  onDismissBanner,
  wikilinks,
  onShowConnections,
}: NoteEditorPanelProps) {
  const [viewMode, setViewMode] = useState<EditorViewMode>("split");
  const [confirmDelete, setConfirmDelete] = useState<boolean>(false);
  const { exportError, exportNote, dismissExportError } = useNoteExport();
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

  const savedNote = isNewDraft ? null : activeNote;
  const saveState = isDirty ? "Unsaved changes" : savedNote ? "Saved" : "New draft";
  const showEditor = viewMode === "edit" || viewMode === "split";
  const showPreview = viewMode === "preview" || viewMode === "split";

  return (
    <section className="note-editor glass" onKeyDown={handleKeyDown}>
      <Banner kind="error" message={error} onDismiss={onDismissBanner} />
      <Banner kind="error" message={exportError} onDismiss={dismissExportError} />
      <Banner kind="success" message={feedback} onDismiss={onDismissBanner} />

      <div className="editor-top">
        <input
          type="text"
          className="editor-title"
          aria-label="Note title"
          placeholder="Untitled note"
          value={draft.title}
          onChange={(event) => onUpdateDraft({ title: event.target.value })}
        />

        <div className="editor-actions">
          <span className={`editor-save-state ${isDirty ? "text-warn" : "muted"}`} role="status">
            {saveState}
          </span>
          {savedNote && !confirmDelete && (
            <>
              <button
                type="button"
                className="link-btn link-btn-neutral"
                disabled={busy || isDirty}
                title={isDirty ? "Save your edits first" : "See the notes connected to this one"}
                onClick={onShowConnections}
              >
                Connections
              </button>
              <button
                type="button"
                className="link-btn link-btn-neutral"
                disabled={busy || isDirty}
                title={
                  isDirty
                    ? "Save your edits before indexing this document"
                    : "Chunk and generate embeddings for this document"
                }
                onClick={() => void onIndex()}
              >
                {isIndexing
                  ? "Indexing..."
                  : savedNote.indexing_status === "indexed"
                    ? "Re-index"
                    : "Index"}
              </button>
              <ExportMenu
                disabled={busy}
                onExport={(format) => void exportNote(format, draft.title, draft.content)}
              />
              <button
                type="button"
                className="link-btn link-btn-danger"
                disabled={busy}
                onClick={() => setConfirmDelete(true)}
              >
                Delete
              </button>
            </>
          )}
          {savedNote && confirmDelete && (
            <>
              <span className="muted">Delete this file?</span>
              <button
                type="button"
                className="btn-danger btn-compact"
                disabled={isDeleting}
                onClick={() => void onDelete(savedNote)}
              >
                {isDeleting ? "Deleting..." : "Delete"}
              </button>
              <button
                type="button"
                className="btn-secondary btn-compact"
                disabled={isDeleting}
                onClick={() => setConfirmDelete(false)}
              >
                Cancel
              </button>
            </>
          )}
          <button
            type="button"
            className="btn-light"
            disabled={!canSave}
            title="Save (Ctrl+S)"
            onClick={triggerSave}
          >
            {isSaving ? "Saving..." : isNewDraft ? "Create" : "Save"}
          </button>
        </div>
      </div>

      <div className="editor-meta">
        <GroupSelector
          value={draft.groupName}
          availableGroups={availableGroups}
          groupCatalog={groupCatalog}
          disabled={busy}
          ariaLabel="Note category"
          onChange={(groupName) => void onChangeCategory(groupName)}
          onManageGroups={onManageGroups}
        />
        <TagSelector
          ref={tagSelectorRef}
          selectedTags={draft.tags}
          availableTags={availableTags}
          disabled={busy}
          onChange={(nextTags) => onUpdateDraft({ tags: nextTags })}
          onCreateTag={onRegisterTag}
        />
        {savedNote && (
          <span className={`editor-index-state status-${savedNote.indexing_status}`}>
            {savedNote.source_type === "import" ? "Imported · " : ""}
            {savedNote.indexing_status}
          </span>
        )}
      </div>

      <MarkdownToolbar
        viewMode={viewMode}
        onChangeViewMode={setViewMode}
        onInsert={handleInsertSnippet}
        disabled={busy}
      />

      <div className={`editor-panes editor-panes-${viewMode}`}>
        {showEditor && (
          <textarea
            ref={textareaRef}
            className="md-textarea"
            aria-label="Markdown content editor"
            placeholder="Write in Markdown"
            value={draft.content}
            onChange={(event) => onUpdateDraft({ content: event.target.value })}
          />
        )}
        {showPreview && <MarkdownPreview content={draft.content} wikilinks={wikilinks} />}
      </div>

      {savedNote && (
        <footer className="editor-footer">
          <LinkedNotes targets={savedNote.wikilinks} wikilinks={wikilinks} />
          <span className="muted editor-file-path">data/{savedNote.file_path}</span>
        </footer>
      )}
    </section>
  );
}
