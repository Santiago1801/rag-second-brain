import { useState, type ReactNode } from "react";

import { AIProviderSettingsPanel } from "./components/AIProviderSettingsPanel";
import { BackupRestorePanel } from "./components/BackupRestorePanel";
import { GroupSettingsPanel } from "./components/GroupSettingsPanel";
import { SystemStatusPanel } from "./components/SystemStatusPanel";
import { useAISettings } from "./hooks/useAISettings";
import { useBackup } from "./hooks/useBackup";
import { useGroupsSettings } from "./hooks/useGroupsSettings";
import type { SystemStatusState } from "./hooks/useSystemStatus";

export type SettingsTab = "status" | "categories" | "provider" | "backup";

const TABS: ReadonlyArray<{ id: SettingsTab; label: string }> = [
  { id: "status", label: "System status" },
  { id: "categories", label: "Categories" },
  { id: "provider", label: "AI provider" },
  { id: "backup", label: "Backup" },
];

export interface SettingsWorkspaceProps {
  apiBaseUrl: string;
  status: SystemStatusState;
  initialTab?: SettingsTab;
  onSignOut?: () => void;
}

export function SettingsWorkspace({
  apiBaseUrl,
  status,
  initialTab = "status",
  onSignOut,
}: SettingsWorkspaceProps) {
  const [activeTab, setActiveTab] = useState<SettingsTab>(initialTab);
  const groupsSettings = useGroupsSettings();
  const aiSettings = useAISettings(status.refresh);
  const backup = useBackup(() => {
    status.refresh();
    groupsSettings.reload();
  });

  const panels: Record<SettingsTab, ReactNode> = {
    status: (
      <SystemStatusPanel
        apiBaseUrl={apiBaseUrl}
        systemHealth={status.systemHealth}
        aiHealth={status.aiHealth}
        isLoading={status.isLoading}
        error={status.error}
        lastCheckedAt={status.lastCheckedAt}
        onRefresh={status.refresh}
      />
    ),
    categories: (
      <GroupSettingsPanel
        groups={groupsSettings.groups}
        isLoading={groupsSettings.isLoading}
        isCreating={groupsSettings.isCreating}
        updatingId={groupsSettings.updatingId}
        deletingId={groupsSettings.deletingId}
        error={groupsSettings.error}
        successMessage={groupsSettings.successMessage}
        onCreate={groupsSettings.createCategory}
        onUpdate={groupsSettings.updateCategory}
        onDelete={groupsSettings.deleteCategory}
      />
    ),
    provider: (
      <AIProviderSettingsPanel
        settings={aiSettings.settings}
        isLoading={aiSettings.isLoading}
        isSaving={aiSettings.isSaving}
        isTesting={aiSettings.isTesting}
        isResetting={aiSettings.isResetting}
        error={aiSettings.error}
        successMessage={aiSettings.successMessage}
        testResult={aiSettings.testResult}
        onSave={aiSettings.saveSettings}
        onReset={aiSettings.resetSettings}
        onTestConnection={aiSettings.testConnection}
      />
    ),
    backup: (
      <BackupRestorePanel
        isExporting={backup.isExporting}
        isImporting={backup.isImporting}
        error={backup.error}
        exportMessage={backup.exportMessage}
        importResult={backup.importResult}
        onExportBackup={backup.exportBackup}
        onImportBackup={backup.importBackup}
      />
    ),
  };

  return (
    <div className="settings-workspace page">
      <nav className="settings-tabs glass" aria-label="Settings sections">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={`list-row ${tab.id === activeTab ? "list-row-active" : ""}`}
            aria-current={tab.id === activeTab ? "true" : undefined}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
        {onSignOut ? (
          <button type="button" className="list-row settings-sign-out" onClick={onSignOut}>
            Sign out
          </button>
        ) : null}
      </nav>

      {/* Every panel stays mounted so unsaved form values survive a tab change. */}
      <div className="settings-panels glass">
        {TABS.map((tab) => (
          <div key={tab.id} hidden={tab.id !== activeTab}>
            {panels[tab.id]}
          </div>
        ))}
      </div>
    </div>
  );
}
