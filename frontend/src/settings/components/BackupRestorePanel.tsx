import { useRef, useState } from "react";

import type { BackupImportResult } from "../../shared/types/backup";

export interface BackupRestorePanelProps {
  isExporting: boolean;
  isImporting: boolean;
  error: string | null;
  exportMessage: string | null;
  importResult: BackupImportResult | null;
  onExportBackup: () => Promise<void>;
  onImportBackup: (file: File, reindex: boolean) => Promise<boolean>;
}

export function BackupRestorePanel({
  isExporting,
  isImporting,
  error,
  exportMessage,
  importResult,
  onExportBackup,
  onImportBackup,
}: BackupRestorePanelProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [reindexAfterRestore, setReindexAfterRestore] = useState<boolean>(true);
  const [confirmedReplace, setConfirmedReplace] = useState<boolean>(false);

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null;
    event.target.value = "";
    setSelectedFile(file);
    setConfirmedReplace(false);
  };

  const handleRestore = async () => {
    if (!selectedFile || !confirmedReplace) {
      return;
    }
    const ok = await onImportBackup(selectedFile, reindexAfterRestore);
    if (ok) {
      setSelectedFile(null);
      setConfirmedReplace(false);
    }
  };

  return (
    <section className="panel settings-section">
      <header className="panel-header">
        <div>
          <h2>Local Backup &amp; Restore (.zip)</h2>
          <p className="muted">
            Export a lightweight portable archive with your notes, imported files, chat history,
            decks, flashcards, SM-2 review logs, and quizzes. Regenerable embeddings and API keys
            are never included.
          </p>
        </div>
      </header>

      {error ? (
        <div className="alert alert-error" role="alert">
          <strong>Backup error:</strong> {error}
        </div>
      ) : null}

      {exportMessage ? (
        <div className="alert alert-ok" role="status">
          {exportMessage}
        </div>
      ) : null}

      <div className="status-grid">
        <article className="card">
          <div className="card-header">
            <h3>Export Portable Backup</h3>
            <span className="badge badge-ok">LOCAL-FIRST</span>
          </div>
          <p className="muted backup-copy">
            Packages <code>data/notes/</code>, <code>data/imports/</code>, and a logical PostgreSQL
            snapshot into a single <code>.zip</code> file ready for cloud drive storage or machine
            migration.
          </p>
          <div className="backup-actions">
            <button
              type="button"
              className="btn-primary"
              onClick={() => void onExportBackup()}
              disabled={isExporting || isImporting}
            >
              {isExporting ? "Building Backup..." : "Export Backup (.zip)"}
            </button>
          </div>
        </article>

        <article className="card">
          <div className="card-header">
            <h3>Restore from Backup</h3>
            <span className="badge badge-warn">REPLACES DATA</span>
          </div>

          <p className="muted backup-copy">
            Upload a previously exported Second Brain <code>.zip</code> archive to restore all local
            notes, imports, chats, and SM-2 learning progress.
          </p>

          <input
            ref={fileInputRef}
            type="file"
            accept=".zip"
            className="visually-hidden"
            onChange={handleFileChange}
          />

          <div className="backup-upload-row">
            <button
              type="button"
              className="btn-secondary"
              onClick={() => fileInputRef.current?.click()}
              disabled={isImporting || isExporting}
            >
              Choose Backup .zip
            </button>
            <span className="muted backup-file-name">
              {selectedFile ? selectedFile.name : "No archive selected"}
            </span>
          </div>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={reindexAfterRestore}
              onChange={(event) => setReindexAfterRestore(event.target.checked)}
              disabled={isImporting}
            />
            <span>Re-index vectors &amp; rebuild semantic graph automatically after restore</span>
          </label>

          {selectedFile ? (
            <div className="alert alert-warn backup-confirm-box" role="alert">
              <p className="backup-confirm-title">
                <strong>Destructive action:</strong> Restoring replaces current local notes,
                imported files, chat history, study decks, flashcards, and quiz attempts.
              </p>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={confirmedReplace}
                  onChange={(event) => setConfirmedReplace(event.target.checked)}
                  disabled={isImporting}
                />
                <span>I understand that my current local data will be replaced</span>
              </label>
              <div className="backup-actions">
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => void handleRestore()}
                  disabled={!confirmedReplace || isImporting}
                >
                  {isImporting ? "Restoring Backup..." : "Confirm & Restore Backup"}
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => {
                    setSelectedFile(null);
                    setConfirmedReplace(false);
                  }}
                  disabled={isImporting}
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : null}
        </article>
      </div>

      {importResult ? (
        <article className="card backup-summary-card" role="status">
          <div className="card-header">
            <h3>Restore Summary</h3>
            <span
              className={`badge ${importResult.reindex_warning ? "badge-warn" : "badge-ok"}`}
            >
              {importResult.reindex_warning ? "RESTORED WITH WARNING" : "RESTORED"}
            </span>
          </div>

          {importResult.reindex_warning ? (
            <div className="alert alert-warn">
              <strong>Reindex notice:</strong> {importResult.reindex_warning}
            </div>
          ) : null}

          {importResult.safety_backup_path ? (
            <p className="muted">
              Your previous data was saved to{" "}
              <code>data/{importResult.safety_backup_path}</code> before restoring.
            </p>
          ) : null}

          <dl className="backup-metrics-grid">
            <div className="backup-metric">
              <dt>Documents</dt>
              <dd>{importResult.documents_restored}</dd>
            </div>
            <div className="backup-metric">
              <dt>Local Files</dt>
              <dd>{importResult.files_restored}</dd>
            </div>
            <div className="backup-metric">
              <dt>Reindexed Docs</dt>
              <dd>{importResult.reindexed_documents}</dd>
            </div>
            <div className="backup-metric">
              <dt>Conversations</dt>
              <dd>{importResult.conversations_restored}</dd>
            </div>
            <div className="backup-metric">
              <dt>Chat Messages</dt>
              <dd>{importResult.messages_restored}</dd>
            </div>
            <div className="backup-metric">
              <dt>Study Decks</dt>
              <dd>{importResult.decks_restored}</dd>
            </div>
            <div className="backup-metric">
              <dt>Flashcards</dt>
              <dd>{importResult.flashcards_restored}</dd>
            </div>
            <div className="backup-metric">
              <dt>SM-2 Review Logs</dt>
              <dd>{importResult.review_logs_restored}</dd>
            </div>
            <div className="backup-metric">
              <dt>Quizzes / Attempts</dt>
              <dd>
                {importResult.quizzes_restored} / {importResult.quiz_attempts_restored}
              </dd>
            </div>
          </dl>
        </article>
      ) : null}
    </section>
  );
}
