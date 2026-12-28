import { useCallback, useState } from "react";

import { saveBlob } from "../../shared/utils/saveBlob";
import { printDocument } from "../services/printDocument";
import { toExportFilename } from "../utils/exportFilename";

export type ExportFormat = "markdown" | "pdf";

export interface NoteExportState {
  exportError: string | null;
  exportNote: (format: ExportFormat, title: string, content: string) => Promise<void>;
  dismissExportError: () => void;
}

export function useNoteExport(): NoteExportState {
  const [exportError, setExportError] = useState<string | null>(null);

  const exportNote = useCallback(async (format: ExportFormat, title: string, content: string) => {
    setExportError(null);
    try {
      if (format === "markdown") {
        const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
        saveBlob(blob, toExportFilename(title, "md"));
      } else {
        await printDocument(title.trim() || "Untitled note", content);
      }
    } catch (err: unknown) {
      setExportError(err instanceof Error ? err.message : "Could not export this document.");
    }
  }, []);

  const dismissExportError = useCallback(() => setExportError(null), []);

  return { exportError, exportNote, dismissExportError };
}
