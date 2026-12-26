import { Suspense, lazy, useCallback, useState } from "react";

import { ChatWorkspace } from "./chat/ChatWorkspace";
import { LearningWorkspace } from "./learning/LearningWorkspace";
import { NotesWorkspace } from "./notes/NotesWorkspace";
import { SettingsWorkspace, type SettingsTab } from "./settings/SettingsWorkspace";
import { useSystemStatus } from "./settings/hooks/useSystemStatus";
import { getApiBaseUrl } from "./shared/api/client";
import { AppShell } from "./shared/components/AppShell";

const GraphWorkspace = lazy(() =>
  import("./graph/GraphWorkspace").then((m) => ({ default: m.GraphWorkspace })),
);

type ModuleKey = "notes" | "chat" | "graph" | "learning" | "settings";

const NAV_ITEMS: ReadonlyArray<{ id: ModuleKey; label: string }> = [
  { id: "notes", label: "Notes" },
  { id: "chat", label: "RAG Chat" },
  { id: "graph", label: "Graph" },
  { id: "learning", label: "Learning" },
  { id: "settings", label: "Settings" },
];

interface AppProps {
  onSignOut?: () => void;
}

export function App({ onSignOut }: AppProps) {
  const [activeModule, setActiveModule] = useState<ModuleKey>("notes");
  const [targetNoteId, setTargetNoteId] = useState<string | null>(null);
  const [studyPreselectedDocIds, setStudyPreselectedDocIds] = useState<string[]>([]);
  const [studyPreselectionNonce, setStudyPreselectionNonce] = useState<number>(0);
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [settingsTab, setSettingsTab] = useState<SettingsTab>("status");
  const status = useSystemStatus();
  const apiBaseUrl = getApiBaseUrl();

  const handleOpenDocument = useCallback((documentId: string) => {
    setTargetNoteId(documentId);
    setActiveModule("notes");
  }, []);

  const handleStartStudyFromGraph = useCallback((documentIds: string[]) => {
    if (documentIds.length === 0) {
      return;
    }
    setStudyPreselectedDocIds(documentIds);
    setStudyPreselectionNonce((prev) => prev + 1);
    setActiveModule("learning");
  }, []);

  const handleNavigate = useCallback((module: ModuleKey) => {
    setSettingsTab("status");
    setActiveModule(module);
  }, []);

  const handleManageCategories = useCallback(() => {
    setSettingsTab("categories");
    setActiveModule("settings");
  }, []);

  const handleAskNotes = useCallback((question: string) => {
    setPendingQuestion(question);
    setActiveModule("chat");
  }, []);

  const handlePendingQuestionConsumed = useCallback(() => {
    setPendingQuestion(null);
  }, []);

  const handleExternalNoteConsumed = useCallback(() => {
    setTargetNoteId(null);
  }, []);

  const handlePreselectionConsumed = useCallback(() => {
    setStudyPreselectedDocIds([]);
  }, []);

  return (
    <AppShell navItems={NAV_ITEMS} activeItem={activeModule} onNavigate={handleNavigate}>
      {activeModule === "notes" && (
        <NotesWorkspace
          externalSelectedNoteId={targetNoteId}
          onExternalNoteConsumed={handleExternalNoteConsumed}
          onOpenDocument={handleOpenDocument}
          onAskNotes={handleAskNotes}
          onOpenSettings={handleManageCategories}
        />
      )}
      {activeModule === "chat" && (
        <ChatWorkspace
          onOpenDocument={handleOpenDocument}
          pendingQuestion={pendingQuestion}
          onPendingQuestionConsumed={handlePendingQuestionConsumed}
        />
      )}
      {activeModule === "graph" && (
        <Suspense
          fallback={
            <div className="empty-state" role="status">
              <p className="muted">Loading graph...</p>
            </div>
          }
        >
          <GraphWorkspace
            onOpenDocument={handleOpenDocument}
            onStartStudyFromGraph={handleStartStudyFromGraph}
          />
        </Suspense>
      )}
      {activeModule === "learning" && (
        <LearningWorkspace
          onOpenDocument={handleOpenDocument}
          preselectedDocumentIds={studyPreselectedDocIds}
          preselectionNonce={studyPreselectionNonce}
          onPreselectionConsumed={handlePreselectionConsumed}
        />
      )}
      {activeModule === "settings" && (
        <SettingsWorkspace
          apiBaseUrl={apiBaseUrl}
          status={status}
          initialTab={settingsTab}
          onSignOut={onSignOut}
        />
      )}
    </AppShell>
  );
}
