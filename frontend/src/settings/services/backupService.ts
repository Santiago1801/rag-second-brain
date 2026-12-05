import { downloadBlob, postFormData } from "../../shared/api/client";
import type { BackupImportResult } from "../../shared/types/backup";

export function exportBackupZip(
  signal?: AbortSignal,
): Promise<{ blob: Blob; filename: string }> {
  return downloadBlob("/api/v1/backup/export", signal);
}

export function importBackupZip(
  file: File,
  reindex: boolean,
  signal?: AbortSignal,
): Promise<BackupImportResult> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("reindex", String(reindex));
  return postFormData<BackupImportResult>("/api/v1/backup/import", formData, signal);
}
