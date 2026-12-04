import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { Note } from "../../shared/types/note";
import {
  createNote,
  deleteNote,
  importDocument,
  indexDocument,
  listNotes,
  reindexAllDocuments,
  updateNote,
} from "../services/notesService";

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
  isImporting: boolean;
  isIndexing: boolean;
  isReindexing: boolean;
  error: string | null;
  feedback: string | null;
  selectNote: (note: Note) => void;
  startNewNote: () => void;
  setSelectedGroup: (group: string | null) => void;
  updateDraft: (patch: Partial<NoteDraft>) => void;
  saveNote: () => Promise<void>;
  deleteActiveNote: () => Promise<void>;
  importFile: (file: File, groupName: string) => Promise<void>;
  indexActiveNote: () => Promise<void>;
  reindexAll: () => Promise<void>;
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

interface UseNotesOptions {
  externalSelectedNoteId?: string | null;
  onExternalNoteConsumed?: () => void;
}

export function useNotes(options?: UseNotesOptions): NotesWorkspaceState {
  const externalSelectedNoteId = options?.externalSelectedNoteId ?? null;
  const onExternalNoteConsumed = options?.onExternalNoteConsumed;

  const [notes, setNotes] = useState<Note[]>([]);
  const [groups, setGroups] = useState<string[]>([]);
  const [selectedGroup, setSelectedGroupState] = useState<string | null>(null);
  const [activeNote, setActiveNote] = useState<Note | null>(null);
  const [isNewDraft, setIsNewDraft] = useState<boolean>(true);
  const [draft, setDraft] = useState<NoteDraft>(EMPTY_DRAFT);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);
  const [isImporting, setIsImporting] = useState<boolean>(false);
  const [isIndexing, setIsIndexing] = useState<boolean>(false);
  const [isReindexing, setIsReindexing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const pendingPreferredNoteIdRef = useRef<string | null>(externalSelectedNoteId);

  const loadNotes = useCallback(
    async (
      groupFilter: string | null,
      loadOptions?: { preferredNoteId?: string | null; keepNewDraft?: boolean; signal?: AbortSignal },
    ) => {
      setIsLoading(true);
      setError(null);
      try {
        const response = await listNotes({ group: groupFilter }, loadOptions?.signal);
        setNotes(response.items);
        setGroups(response.groups);

        if (loadOptions?.keepNewDraft) {
          return;
        }

        const preferredId = loadOptions?.preferredNoteId;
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
    const preferredNoteId = pendingPreferredNoteIdRef.current;
    pendingPreferredNoteIdRef.current = null;
    void loadNotes(selectedGroup, { preferredNoteId, signal: controller.signal });
    return () => controller.abort();
  }, [loadNotes, selectedGroup]);

  useEffect(() => {
    if (!externalSelectedNoteId) {
      return;
    }

    const matched = notes.find((item) => item.id === externalSelectedNoteId);
    if (matched) {
      setActiveNote(matched);
      setIsNewDraft(false);
      setDraft(noteToDraft(matched));
      setError(null);
      setFeedback(null);
      onExternalNoteConsumed?.();
      return;
    }

    if (selectedGroup !== null) {
      pendingPreferredNoteIdRef.current = externalSelectedNoteId;
      setSelectedGroupState(null);
    } else if (!isLoading) {
      pendingPreferredNoteIdRef.current = externalSelectedNoteId;
      void loadNotes(null, { preferredNoteId: externalSelectedNoteId }).finally(() => {
        onExternalNoteConsumed?.();
      });
    }
  }, [externalSelectedNoteId, isLoading, loadNotes, notes, onExternalNoteConsumed, selectedGroup]);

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
        pendingPreferredNoteIdRef.current = saved.id;
        setSelectedGroupState(nextGroupFilter);
      } else {
        await loadNotes(nextGroupFilter, { preferredNoteId: saved.id });
      }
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

  const importFile = useCallback(
    async (file: File, groupName: string) => {
      setIsImporting(true);
      setError(null);
      setFeedback(null);

      try {
        const result = await importDocument({
          file,
          groupName: groupName.trim() || "General",
          autoIndex: true,
        });

        const nextGroupFilter =
          selectedGroup !== null && selectedGroup !== result.document.group_name
            ? null
            : selectedGroup;

        if (nextGroupFilter !== selectedGroup) {
          pendingPreferredNoteIdRef.current = result.document.id;
          setSelectedGroupState(nextGroupFilter);
        } else {
          await loadNotes(nextGroupFilter, { preferredNoteId: result.document.id });
        }

        if (result.indexing_warning) {
          setFeedback(
            `Imported "${result.document.title}" to data/${result.document.file_path}, ` +
              `but indexing failed: ${result.indexing_warning}`,
          );
        } else {
          setFeedback(
            `Imported "${result.document.title}" (${result.chunks_indexed} ` +
              `${result.chunks_indexed === 1 ? "chunk" : "chunks"} indexed).`,
          );
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : "Failed to import document.";
        setError(message);
      } finally {
        setIsImporting(false);
      }
    },
    [loadNotes, selectedGroup],
  );

  const indexActiveNote = useCallback(async () => {
    if (activeNote === null) {
      return;
    }

    setIsIndexing(true);
    setError(null);
    setFeedback(null);

    try {
      const result = await indexDocument(activeNote.id, true);
      await loadNotes(selectedGroup, { preferredNoteId: activeNote.id });
      setFeedback(
        `Indexed ${result.chunks_indexed} ${result.chunks_indexed === 1 ? "chunk" : "chunks"} ` +
          `with ${result.embedding_model} (${result.embedding_dimensions}d).`,
      );
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to index document.";
      setError(message);
    } finally {
      setIsIndexing(false);
    }
  }, [activeNote, loadNotes, selectedGroup]);

  const reindexAll = useCallback(async () => {
    setIsReindexing(true);
    setError(null);
    setFeedback(null);

    try {
      const summary = await reindexAllDocuments(true);
      await loadNotes(selectedGroup, {
        preferredNoteId: activeNote?.id ?? null,
        keepNewDraft: isNewDraft,
      });
      setFeedback(
        `Reindexed ${summary.indexed_documents}/${summary.total_documents} documents ` +
          `(${summary.total_chunks} chunks, ${summary.embedding_model}).` +
          (summary.failed_documents > 0 ? ` ${summary.failed_documents} failed.` : ""),
      );
    } catch (err) {
      const message = err instanceof Error ? err.message : "Failed to reindex documents.";
      setError(message);
    } finally {
      setIsReindexing(false);
    }
  }, [activeNote?.id, isNewDraft, loadNotes, selectedGroup]);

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
    isImporting,
    isIndexing,
    isReindexing,
    error,
    feedback,
    selectNote,
    startNewNote,
    setSelectedGroup,
    updateDraft,
    saveNote,
    deleteActiveNote,
    importFile,
    indexActiveNote,
    reindexAll,
    refresh,
    dismissBanner,
  };
}
