export type IndexingStatus = "pending" | "indexed" | "failed";

export type DocumentSourceType = "note" | "import";

export interface Note {
  id: string;
  title: string;
  slug: string;
  group_name: string;
  tags: string[];
  content: string;
  content_hash: string;
  file_path: string;
  source_type: DocumentSourceType;
  indexing_status: IndexingStatus;
  wikilinks: string[];
  created_at: string;
  updated_at: string;
}

export interface CreateNoteInput {
  title: string;
  group_name: string;
  tags: string[];
  content: string;
}

export interface UpdateNoteInput {
  title?: string;
  group_name?: string;
  tags?: string[];
  content?: string;
}

export interface NoteListResponse {
  items: Note[];
  groups: string[];
  tags?: string[];
}
