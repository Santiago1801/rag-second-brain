import { NoteEditorPanel } from "./components/NoteEditorPanel";
import { NoteListSidebar } from "./components/NoteListSidebar";
import { useNotes } from "./hooks/useNotes";

interface NotesWorkspaceProps {
  externalSelectedNoteId?: string | null;
  onExternalNoteConsumed?: () => void;
  onOpenSettings?: () => void;
}

export function NotesWorkspace({
  externalSelectedNoteId = null,
  onExternalNoteConsumed,
  onOpenSettings,
}: NotesWorkspaceProps) {
  const state = useNotes({ externalSelectedNoteId, onExternalNoteConsumed });

  return (
    <div className="notes-workspace">
      <NoteListSidebar
        notes={state.notes}
        groups={state.groups}
        groupCatalog={state.groupCatalog}
        selectedGroup={state.selectedGroup}
        activeNoteId={state.activeNote?.id ?? null}
        isNewDraft={state.isNewDraft}
        isLoading={state.isLoading}
        isImporting={state.isImporting}
        isReindexing={state.isReindexing}
        onSelectGroup={state.setSelectedGroup}
        onManageGroups={onOpenSettings}
        onSelectNote={state.selectNote}
        onCreateNew={state.startNewNote}
        onImportFile={state.importFile}
        onReindexAll={state.reindexAll}
      />

      <NoteEditorPanel
        activeNote={state.activeNote}
        isNewDraft={state.isNewDraft}
        draft={state.draft}
        availableGroups={state.groups}
        groupCatalog={state.groupCatalog}
        availableTags={state.availableTags}
        isDirty={state.isDirty}
        isSaving={state.isSaving}
        isDeleting={state.isDeleting}
        isIndexing={state.isIndexing}
        error={state.error}
        feedback={state.feedback}
        onUpdateDraft={state.updateDraft}
        onManageGroups={onOpenSettings}
        onRegisterTag={state.registerTag}
        onSave={state.saveNote}
        onIndex={state.indexActiveNote}
        onDelete={state.deleteActiveNote}
        onDismissBanner={state.dismissBanner}
      />
    </div>
  );
}
