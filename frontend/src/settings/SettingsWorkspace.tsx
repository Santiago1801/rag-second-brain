import { AIProviderSettingsPanel } from "./components/AIProviderSettingsPanel";
import { BackupRestorePanel } from "./components/BackupRestorePanel";
import { SystemStatusPanel } from "./components/SystemStatusPanel";
import { useAISettings } from "./hooks/useAISettings";
import { useBackup } from "./hooks/useBackup";
import type { SystemStatusState } from "./hooks/useSystemStatus";

export interface SettingsWorkspaceProps {
  apiBaseUrl: string;
  status: SystemStatusState;
}

export function SettingsWorkspace({ apiBaseUrl, status }: SettingsWorkspaceProps) {
  const aiSettings = useAISettings(status.refresh);
  const backup = useBackup(status.refresh);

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
