import {
  deleteRequest,
  getJson,
  postFormData,
  postJson,
  putJson,
} from "../../shared/api/client";
import type {
  CreateNoteInput,
  Note,
  NoteListResponse,
  UpdateNoteInput,
} from "../../shared/types/note";
import type {
  ImportDocumentResponse,
  IndexDocumentResponse,
  ReindexAllResponse,
} from "../../shared/types/rag";

export function listNotes(
  filters?: { group?: string | null; tag?: string | null },
  signal?: AbortSignal,
): Promise<NoteListResponse> {
  const params = new URLSearchParams();
  if (filters?.group) {
    params.set("group", filters.group);
  }
  if (filters?.tag) {
    params.set("tag", filters.tag);
  }
  const query = params.toString();
  const path = query ? `/api/v1/notes?${query}` : "/api/v1/notes";
  return getJson<NoteListResponse>(path, signal);
}

export function getNote(noteId: string, signal?: AbortSignal): Promise<Note> {
  return getJson<Note>(`/api/v1/notes/${encodeURIComponent(noteId)}`, signal);
}

export function createNote(payload: CreateNoteInput): Promise<Note> {
  return postJson<Note, CreateNoteInput>("/api/v1/notes", payload);
}

export function updateNote(noteId: string, payload: UpdateNoteInput): Promise<Note> {
  return putJson<Note, UpdateNoteInput>(`/api/v1/notes/${encodeURIComponent(noteId)}`, payload);
}

export function deleteNote(noteId: string): Promise<void> {
  return deleteRequest(`/api/v1/notes/${encodeURIComponent(noteId)}`);
}

export function importDocument(input: {
  file: File;
  groupName?: string;
  tags?: string;
  autoIndex?: boolean;
}): Promise<ImportDocumentResponse> {
  const formData = new FormData();
  formData.append("file", input.file);
  formData.append("group_name", input.groupName?.trim() || "General");
  formData.append("tags", input.tags ?? "");
  formData.append("auto_index", String(input.autoIndex ?? true));
  return postFormData<ImportDocumentResponse>("/api/v1/documents/import", formData);
}

export function indexDocument(
  documentId: string,
  force = true,
): Promise<IndexDocumentResponse> {
  const path = `/api/v1/documents/${encodeURIComponent(documentId)}/index?force=${String(force)}`;
  return postJson<IndexDocumentResponse, Record<string, never>>(path, {});
}

export function reindexAllDocuments(force = true): Promise<ReindexAllResponse> {
  const path = `/api/v1/documents/reindex?force=${String(force)}`;
  return postJson<ReindexAllResponse, Record<string, never>>(path, {});
}
