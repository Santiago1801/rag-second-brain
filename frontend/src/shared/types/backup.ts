export interface BackupImportResult {
  documents_restored: number;
  conversations_restored: number;
  messages_restored: number;
  decks_restored: number;
  flashcards_restored: number;
  review_logs_restored: number;
  quizzes_restored: number;
  quiz_attempts_restored: number;
  files_restored: number;
  reindexed_documents: number;
  reindex_warning: string | null;
  safety_backup_path: string | null;
}
