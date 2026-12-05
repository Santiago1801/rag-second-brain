import { useCallback, useState } from "react";

import { ChatWorkspace } from "./chat/ChatWorkspace";
import { GraphPlaceholder } from "./graph/GraphPlaceholder";
import { LearningWorkspace } from "./learning/LearningWorkspace";
import { NotesWorkspace } from "./notes/NotesWorkspace";
import { SystemStatusPanel } from "./settings/components/SystemStatusPanel";
import { useSystemStatus } from "./settings/hooks/useSystemStatus";
import { getApiBaseUrl } from "./shared/api/client";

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
  const status = useSystemStatus();
  const apiBaseUrl = getApiBaseUrl();

  const handleOpenDocument = useCallback((documentId: string) => {
    setTargetNoteId(documentId);
    setActiveModule("notes");
  }, []);

  const handleExternalNoteConsumed = useCallback(() => {
    setTargetNoteId(null);
  }, []);

  const isWideModule = activeModule === "notes" || activeModule === "chat";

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
        {activeModule === "graph" && <GraphPlaceholder />}
        {activeModule === "learning" && (
          <LearningWorkspace onOpenDocument={handleOpenDocument} />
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
