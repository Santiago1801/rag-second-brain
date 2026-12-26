import { useMemo, useState } from "react";

import { HeaderAction } from "../shared/components/AppShell";
import { Banner } from "../shared/components/Banner";
import type { WikilinkNavigation } from "./components/MarkdownPreview";
import { NoteConnectionsView } from "./components/NoteConnectionsView";
import { NoteEditorPanel } from "./components/NoteEditorPanel";
import { NoteListSidebar } from "./components/NoteListSidebar";
import { useNotes } from "./hooks/useNotes";
import { findNoteByWikilink } from "./utils/wikilinks";

interface NotesWorkspaceProps {
  externalSelectedNoteId?: string | null;
  onExternalNoteConsumed?: () => void;
  onOpenDocument: (documentId: string) => void;
  onAskNotes: (question: string) => void;
  onOpenSettings?: () => void;
}

type NotesView = "editor" | "connections";

export function NotesWorkspace({
  externalSelectedNoteId = null,
  onExternalNoteConsumed,
  onOpenDocument,
  onAskNotes,
  onOpenSettings,
}: NotesWorkspaceProps) {
  const state = useNotes({ externalSelectedNoteId, onExternalNoteConsumed });
  const [view, setView] = useState<NotesView>("editor");
  const { notes, groupCatalog, isDirty, selectNote } = state;

  const groupColors = useMemo(() => {
    const colors: Record<string, string> = {};
    for (const group of groupCatalog) {
      if (group.color) {
        colors[group.name.trim().toLowerCase()] = group.color;
      }
    }
    return colors;
  }, [groupCatalog]);

  const wikilinks = useMemo<WikilinkNavigation>(
    () => ({
      getBlockedReason: (target) => {
        if (!findNoteByWikilink(notes, target)) {
          return "No note with this title in the current list";
        }
        return isDirty ? "Save your edits before opening another note" : null;
      },
      onOpen: (target) => {
        const note = findNoteByWikilink(notes, target);
        if (note) {
          selectNote(note);
        }
      },
    }),
    [isDirty, notes, selectNote],
  );

  const connectedNote =
    view === "connections" && !state.isNewDraft && state.activeNote ? state.activeNote : null;

  const handleCreateNote = () => {
    setView("editor");
    state.startNewNote();
  };

  return (
    <div
      className={`notes-workspace workspace-fill ${
        connectedNote ? "notes-workspace-connections" : ""
      }`}
    >
      <HeaderAction>
        <button type="button" className="btn-primary" onClick={handleCreateNote}>
          New note
        </button>
      </HeaderAction>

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
        isBusy={state.isSaving || state.isDeleting || state.isIndexing}
        onSelectGroup={state.setSelectedGroup}
        onManageGroups={onOpenSettings}
        onSelectNote={state.selectNote}
        onDeleteNote={state.removeNote}
        onImportFile={state.importFile}
        onReindexAll={state.reindexAll}
      />

      {connectedNote ? (
        <>
          <NoteConnectionsView
            note={connectedNote}
            groupColors={groupColors}
            wikilinks={wikilinks}
            onOpenNote={onOpenDocument}
            onAsk={onAskNotes}
            onEdit={() => setView("editor")}
          />
          <div className="floating-banners">
            <Banner kind="error" message={state.error} onDismiss={state.dismissBanner} />
            <Banner kind="success" message={state.feedback} onDismiss={state.dismissBanner} />
          </div>
        </>
      ) : (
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
          onChangeCategory={state.changeCategory}
          onManageGroups={onOpenSettings}
          onRegisterTag={state.registerTag}
          onSave={state.saveNote}
          onIndex={state.indexActiveNote}
          onDelete={state.removeNote}
          onDismissBanner={state.dismissBanner}
          wikilinks={wikilinks}
          onShowConnections={() => setView("connections")}
        />
      )}
    </div>
  );
}
