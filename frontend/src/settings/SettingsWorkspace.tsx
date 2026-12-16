import { AIProviderSettingsPanel } from "./components/AIProviderSettingsPanel";
import { BackupRestorePanel } from "./components/BackupRestorePanel";
import { GroupSettingsPanel } from "./components/GroupSettingsPanel";
import { SystemStatusPanel } from "./components/SystemStatusPanel";
import { useAISettings } from "./hooks/useAISettings";
import { useBackup } from "./hooks/useBackup";
import { useGroupsSettings } from "./hooks/useGroupsSettings";
import type { SystemStatusState } from "./hooks/useSystemStatus";

export interface SettingsWorkspaceProps {
  apiBaseUrl: string;
  status: SystemStatusState;
}

export function SettingsWorkspace({ apiBaseUrl, status }: SettingsWorkspaceProps) {
  const groupsSettings = useGroupsSettings();
  const aiSettings = useAISettings(status.refresh);
  const backup = useBackup(() => {
    status.refresh();
    groupsSettings.reload();
  });

  return (
    <div className="settings-workspace">
      <SystemStatusPanel
        apiBaseUrl={apiBaseUrl}
        systemHealth={status.systemHealth}
        aiHealth={status.aiHealth}
        isLoading={status.isLoading}
        error={status.error}
        lastCheckedAt={status.lastCheckedAt}
        onRefresh={status.refresh}
      />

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

      <BackupRestorePanel
        isExporting={backup.isExporting}
        isImporting={backup.isImporting}
        error={backup.error}
        exportMessage={backup.exportMessage}
        importResult={backup.importResult}
        onExportBackup={backup.exportBackup}
        onImportBackup={backup.importBackup}
      />
    </div>
  );
}
