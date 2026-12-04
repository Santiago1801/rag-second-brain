import { deleteRequest, getJson, postJson, putJson } from "../../shared/api/client";
import type {
  CreateNoteInput,
  Note,
  NoteListResponse,
  UpdateNoteInput,
} from "../../shared/types/note";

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
