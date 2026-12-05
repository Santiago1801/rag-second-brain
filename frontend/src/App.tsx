import { Suspense, lazy, useCallback, useState } from "react";

import { ChatWorkspace } from "./chat/ChatWorkspace";
import { LearningWorkspace } from "./learning/LearningWorkspace";
import { NotesWorkspace } from "./notes/NotesWorkspace";
import { SystemStatusPanel } from "./settings/components/SystemStatusPanel";
import { useSystemStatus } from "./settings/hooks/useSystemStatus";
import { getApiBaseUrl } from "./shared/api/client";

const GraphWorkspace = lazy(() =>
  import("./graph/GraphWorkspace").then((m) => ({ default: m.GraphWorkspace })),
);

type ModuleKey = "notes" | "chat" | "graph" | "learning" | "settings";

const NAV_ITEMS: ReadonlyArray<{ id: ModuleKey; label: string }> = [
  { id: "notes", label: "Notes" },
  { id: "chat", label: "RAG Chat" },
  { id: "graph", label: "Knowledge Graph" },
  { id: "learning", label: "Learning Mode" },
  { id: "settings", label: "Settings & Status" },
];

export function App() {
  const [activeModule, setActiveModule] = useState<ModuleKey>("notes");
  const [targetNoteId, setTargetNoteId] = useState<string | null>(null);
  const [studyPreselectedDocIds, setStudyPreselectedDocIds] = useState<string[]>([]);
  const [studyPreselectionNonce, setStudyPreselectionNonce] = useState<number>(0);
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

  const handleExternalNoteConsumed = useCallback(() => {
    setTargetNoteId(null);
  }, []);

  const handlePreselectionConsumed = useCallback(() => {
    setStudyPreselectedDocIds([]);
  }, []);

  const isWideModule =
    activeModule === "notes" || activeModule === "chat" || activeModule === "graph";

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Workspace navigation">
        <div className="brand">
          <span className="brand-title">Second Brain</span>
          <span className="brand-subtitle">Local RAG &amp; Learning</span>
        </div>

        <nav className="nav-list">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${activeModule === item.id ? "nav-item-active" : ""}`}
              onClick={() => setActiveModule(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </aside>

      <main className={`content ${isWideModule ? "content-wide" : ""}`}>
        {activeModule === "notes" && (
          <NotesWorkspace
            externalSelectedNoteId={targetNoteId}
            onExternalNoteConsumed={handleExternalNoteConsumed}
          />
        )}
        {activeModule === "chat" && <ChatWorkspace onOpenDocument={handleOpenDocument} />}
        {activeModule === "graph" && (
          <Suspense
            fallback={
              <div className="panel" role="status">
                <p className="muted">Loading Knowledge Graph...</p>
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
          <SystemStatusPanel
            apiBaseUrl={apiBaseUrl}
            systemHealth={status.systemHealth}
            aiHealth={status.aiHealth}
            isLoading={status.isLoading}
            error={status.error}
            lastCheckedAt={status.lastCheckedAt}
            onRefresh={status.refresh}
          />
        )}
      </main>
    </div>
  );
}
