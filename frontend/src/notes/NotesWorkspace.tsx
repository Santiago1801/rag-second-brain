import { NoteEditorPanel } from "./components/NoteEditorPanel";
import { NoteListSidebar } from "./components/NoteListSidebar";
import { useNotes } from "./hooks/useNotes";

export function NotesWorkspace() {
  const state = useNotes();

  return (
    <div className="notes-workspace">
      <NoteListSidebar
        notes={state.notes}
        groups={state.groups}
        selectedGroup={state.selectedGroup}
        activeNoteId={state.activeNote?.id ?? null}
        isNewDraft={state.isNewDraft}
        isLoading={state.isLoading}
        onSelectGroup={state.setSelectedGroup}
        onSelectNote={state.selectNote}
        onCreateNew={state.startNewNote}
      />

      <NoteEditorPanel
        activeNote={state.activeNote}
        isNewDraft={state.isNewDraft}
        draft={state.draft}
        availableGroups={state.groups}
        isDirty={state.isDirty}
        isSaving={state.isSaving}
        isDeleting={state.isDeleting}
        error={state.error}
        feedback={state.feedback}
        onUpdateDraft={state.updateDraft}
        onSave={state.saveNote}
        onDelete={state.deleteActiveNote}
        onDismissBanner={state.dismissBanner}
      />
    </div>
  );
}
