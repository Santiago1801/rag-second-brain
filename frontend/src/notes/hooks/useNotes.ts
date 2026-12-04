import { useCallback, useEffect, useMemo, useState } from "react";

import type { Note } from "../../shared/types/note";
import { createNote, deleteNote, listNotes, updateNote } from "../services/notesService";

export interface NoteDraft {
  title: string;
  groupName: string;
  tagsInput: string;
  content: string;
}

export interface NotesWorkspaceState {
  notes: Note[];
  groups: string[];
  selectedGroup: string | null;
  activeNote: Note | null;
  isNewDraft: boolean;
  draft: NoteDraft;
  isDirty: boolean;
  isLoading: boolean;
  isSaving: boolean;
  isDeleting: boolean;
  error: string | null;
  feedback: string | null;
  selectNote: (note: Note) => void;
  startNewNote: () => void;
  setSelectedGroup: (group: string | null) => void;
  updateDraft: (patch: Partial<NoteDraft>) => void;
  saveNote: () => Promise<void>;
  deleteActiveNote: () => Promise<void>;
  refresh: () => Promise<void>;
  dismissBanner: () => void;
}

const EMPTY_DRAFT: NoteDraft = {
  title: "",
  groupName: "General",
  tagsInput: "",
  content: "",
};

export function parseTagsInput(raw: string): string[] {
  const seen = new Set<string>();
  const tags: string[] = [];
  for (const part of raw.split(",")) {
    const cleaned = part.trim();
    if (cleaned.length > 0 && !seen.has(cleaned)) {
      seen.add(cleaned);
      tags.push(cleaned);
    }
  }
  return tags;
}

function noteToDraft(note: Note): NoteDraft {
  return {
    title: note.title,
    groupName: note.group_name,
    tagsInput: note.tags.join(", "),
    content: note.content,
  };
}

function sameStringArray(a: readonly string[], b: readonly string[]): boolean {
  if (a.length !== b.length) {
    return false;
  }
  return a.every((item, index) => item === b[index]);
}

export function useNotes(): NotesWorkspaceState {
  const [notes, setNotes] = useState<Note[]>([]);
  const [groups, setGroups] = useState<string[]>([]);
  const [selectedGroup, setSelectedGroupState] = useState<string | null>(null);
  const [activeNote, setActiveNote] = useState<Note | null>(null);
  const [isNewDraft, setIsNewDraft] = useState<boolean>(true);
  const [draft, setDraft] = useState<NoteDraft>(EMPTY_DRAFT);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadNotes = useCallback(
    async (
      groupFilter: string | null,
      options?: { preferredNoteId?: string | null; keepNewDraft?: boolean; signal?: AbortSignal },
    ) => {
      setIsLoading(true);
      setError(null);
      try {
        const response = await listNotes({ group: groupFilter }, options?.signal);
        setNotes(response.items);
        setGroups(response.groups);

        if (options?.keepNewDraft) {
          return;
        }

        const preferredId = options?.preferredNoteId;
        if (preferredId) {
          const matched = response.items.find((item) => item.id === preferredId);
          if (matched) {
            setActiveNote(matched);
            setIsNewDraft(false);
            setDraft(noteToDraft(matched));
            return;
          }
        }

        if (response.items.length > 0) {
          const first = response.items[0];
          setActiveNote(first);
          setIsNewDraft(false);
          setDraft(noteToDraft(first));
        } else {
          setActiveNote(null);
          setIsNewDraft(true);
          setDraft({
            ...EMPTY_DRAFT,
            groupName: groupFilter ?? "General",
          });
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        const message = err instanceof Error ? err.message : "Failed to load notes.";
        setError(message);
      } finally {
        setIsLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadNotes(selectedGroup, { signal: controller.signal });
    return () => controller.abort();
  }, [loadNotes, selectedGroup]);

  const isDirty = useMemo(() => {
    const normalizedGroup = draft.groupName.trim() || "General";
    const normalizedTags = parseTagsInput(draft.tagsInput);

    if (isNewDraft || activeNote === null) {
      return (
        draft.title.trim().length > 0 ||
        draft.content.trim().length > 0 ||
        normalizedTags.length > 0
      );
    }

    return (
      draft.title.trim() !== activeNote.title ||
      normalizedGroup !== activeNote.group_name ||
      !sameStringArray(normalizedTags, activeNote.tags) ||
      draft.content !== activeNote.content
    );
  }, [activeNote, draft, isNewDraft]);

  const selectNote = useCallback((note: Note) => {
    setActiveNote(note);
    setIsNewDraft(false);
    setDraft(noteToDraft(note));
    setError(null);
    setFeedback(null);
  }, []);

  const startNewNote = useCallback(() => {
    setActiveNote(null);
    setIsNewDraft(true);
    setDraft({
      ...EMPTY_DRAFT,
      groupName: selectedGroup ?? "General",
    });
    setError(null);
    setFeedback(null);
  }, [selectedGroup]);

  const setSelectedGroup = useCallback((group: string | null) => {
    setSelectedGroupState(group);
    setFeedback(null);
  }, []);

  const updateDraft = useCallback((patch: Partial<NoteDraft>) => {
    setDraft((current) => ({ ...current, ...patch }));
  }, []);

  const saveNote = useCallback(async () => {
    const cleanedTitle = draft.title.trim();
    if (cleanedTitle.length === 0) {
      setError("Note title cannot be empty.");
      return;
    }

    const cleanedGroup = draft.groupName.trim() || "General";
    const cleanedTags = parseTagsInput(draft.tagsInput);

    setIsSaving(true);
    setError(null);
    setFeedback(null);

    try {
      let saved: Note;
      if (isNewDraft || activeNote === null) {
        saved = await createNote({
          title: cleanedTitle,
          group_name: cleanedGroup,
          tags: cleanedTags,
          content: draft.content,
        });
      } else {
        saved = await updateNote(activeNote.id, {
          title: cleanedTitle,
          group_name: cleanedGroup,
          tags: cleanedTags,
          content: draft.content,
        });
      }

      setActiveNote(saved);
      setIsNewDraft(false);
      setDraft(noteToDraft(saved));

      const nextGroupFilter =
        selectedGroup !== null && selectedGroup !== saved.group_name ? null : selectedGroup;
      if (nextGroupFilter !== selectedGroup) {
        setSelectedGroupState(nextGroupFilter);
      }
      await loadNotes(nextGroupFilter, { preferredNoteId: saved.id });
      setFeedback(`Saved to data/${saved.file_path}`);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to save note.";
      setError(message);
    } finally {
      setIsSaving(false);
    }
  }, [activeNote, draft, isNewDraft, loadNotes, selectedGroup]);

  const deleteActiveNote = useCallback(async () => {
    if (activeNote === null) {
      return;
    }

    setIsDeleting(true);
    setError(null);
    setFeedback(null);

    try {
      const deletedTitle = activeNote.title;
      await deleteNote(activeNote.id);
      await loadNotes(selectedGroup);
      setFeedback(`Deleted "${deletedTitle}".`);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to delete note.";
      setError(message);
    } finally {
      setIsDeleting(false);
    }
  }, [activeNote, loadNotes, selectedGroup]);

  const refresh = useCallback(async () => {
    await loadNotes(selectedGroup, {
      preferredNoteId: activeNote?.id ?? null,
      keepNewDraft: isNewDraft,
    });
  }, [activeNote?.id, isNewDraft, loadNotes, selectedGroup]);

  const dismissBanner = useCallback(() => {
    setError(null);
    setFeedback(null);
  }, []);

  return {
    notes,
    groups,
    selectedGroup,
    activeNote,
    isNewDraft,
    draft,
    isDirty,
    isLoading,
    isSaving,
    isDeleting,
    error,
    feedback,
    selectNote,
    startNewNote,
    setSelectedGroup,
    updateDraft,
    saveNote,
    deleteActiveNote,
    refresh,
    dismissBanner,
  };
}
