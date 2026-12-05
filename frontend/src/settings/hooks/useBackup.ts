import { useCallback, useState } from "react";

import type { BackupImportResult } from "../../shared/types/backup";
import { exportBackupZip, importBackupZip } from "../services/backupService";

export interface UseBackupState {
  isExporting: boolean;
  isImporting: boolean;
  error: string | null;
  exportMessage: string | null;
  importResult: BackupImportResult | null;
  exportBackup: () => Promise<void>;
  importBackup: (file: File, reindex: boolean) => Promise<boolean>;
  clearMessages: () => void;
}

export function useBackup(onRestoreCompleted?: () => void): UseBackupState {
  const [isExporting, setIsExporting] = useState<boolean>(false);
  const [isImporting, setIsImporting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [exportMessage, setExportMessage] = useState<string | null>(null);
  const [importResult, setImportResult] = useState<BackupImportResult | null>(null);

  const clearMessages = useCallback(() => {
    setError(null);
    setExportMessage(null);
    setImportResult(null);
  }, []);

  const exportBackup = useCallback(async () => {
    setIsExporting(true);
    setError(null);
    setExportMessage(null);
    try {
      const { blob, filename } = await exportBackupZip();
      const objectUrl = URL.createObjectURL(blob);
      try {
        const anchor = document.createElement("a");
        anchor.href = objectUrl;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
      } finally {
        URL.revokeObjectURL(objectUrl);
      }
      setExportMessage(`Backup archive downloaded: ${filename}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not export backup archive.");
    } finally {
      setIsExporting(false);
    }
  }, []);

  const importBackup = useCallback(
    async (file: File, reindex: boolean): Promise<boolean> => {
      setIsImporting(true);
      setError(null);
      setExportMessage(null);
      setImportResult(null);
      try {
        const result = await importBackupZip(file, reindex);
        setImportResult(result);
        onRestoreCompleted?.();
        return true;
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Could not restore backup archive.");
        return false;
      } finally {
        setIsImporting(false);
      }
    },
    [onRestoreCompleted],
  );

  return {
    isExporting,
    isImporting,
    error,
    exportMessage,
    importResult,
    exportBackup,
    importBackup,
    clearMessages,
  };
}
