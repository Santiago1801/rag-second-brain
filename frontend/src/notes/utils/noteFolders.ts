import type { Note } from "../../shared/types/note";

export interface NoteFolder {
  key: string;
  name: string;
  notes: Note[];
}

export function noteFolderKey(groupName: string): string {
  return groupName.trim().toLowerCase();
}

/** Group notes by category, following the catalog order; unknown categories go last. */
export function buildNoteFolders(
  notes: readonly Note[],
  orderedGroups: readonly string[],
): NoteFolder[] {
  const folders = new Map<string, NoteFolder>();
  for (const name of orderedGroups) {
    const key = noteFolderKey(name);
    folders.set(key, { key, name, notes: [] });
  }
  for (const note of notes) {
    const key = noteFolderKey(note.group_name);
    const folder = folders.get(key);
    if (folder) {
      folder.notes.push(note);
    } else {
      folders.set(key, { key, name: note.group_name, notes: [note] });
    }
  }
  return [...folders.values()].filter((folder) => folder.notes.length > 0);
}
