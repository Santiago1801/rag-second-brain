import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { listGroups } from "../../shared/services/groupsService";
import type { GroupCategory } from "../../shared/types/group";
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
import {
  DEFAULT_GROUP_NAME,
  dedupeNormalizedTags,
  findCanonicalMatch,
  mergeGroups,
  mergeTags,
  normalizeGroupName,
  normalizeTagName,
} from "../utils/metadataHelpers";

export interface NoteDraft {
  title: string;
  groupName: string;
  tags: string[];
  content: string;
}

export interface NotesWorkspaceState {
  notes: Note[];
  groups: string[];
  groupCatalog: GroupCategory[];
  availableTags: string[];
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
  registerTag: (rawTag: string) => string;
  updateDraft: (patch: Partial<NoteDraft>) => void;
  saveNote: (overrides?: { tags?: string[] }) => Promise<void>;
  changeCategory: (groupName: string) => Promise<void>;
  removeNote: (note: Note) => Promise<void>;
  importFile: (file: File, groupName: string) => Promise<void>;
  indexActiveNote: () => Promise<void>;
  reindexAll: () => Promise<void>;
  refresh: () => Promise<void>;
  dismissBanner: () => void;
}

const EMPTY_DRAFT: NoteDraft = {
  title: "",
  groupName: DEFAULT_GROUP_NAME,
  tags: [],
  content: "",
};

function noteToDraft(note: Note): NoteDraft {
  return {
    title: note.title,
    groupName: note.group_name,
    tags: [...note.tags],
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
  const [backendGroups, setBackendGroups] = useState<string[]>([]);
  const [groupCatalog, setGroupCatalog] = useState<GroupCategory[]>([]);
  const [backendTags, setBackendTags] = useState<string[]>([]);
  const [sessionTags, setSessionTags] = useState<string[]>([]);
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

  // Read after awaits, when the user may already have opened another note.
  const activeNoteIdRef = useRef<string | null>(null);
  activeNoteIdRef.current = activeNote?.id ?? null;

  const pendingPreferredNoteIdRef = useRef<string | null>(externalSelectedNoteId);

  const groups = useMemo(
    () =>
      groupCatalog.length > 0
        ? groupCatalog.map((item) => item.name)
        : mergeGroups(backendGroups, []),
    [backendGroups, groupCatalog],
  );

  const availableTags = useMemo(
    () => mergeTags(backendTags, sessionTags, draft.tags),
    [backendTags, sessionTags, draft.tags],
  );

  const loadNotes = useCallback(
    async (
      groupFilter: string | null,
      loadOptions?: { preferredNoteId?: string | null; keepEditor?: boolean; signal?: AbortSignal },
    ) => {
      setIsLoading(true);
      setError(null);
      try {
        const [response, catalogResp] = await Promise.all([
          listNotes({ group: groupFilter }, loadOptions?.signal),
          listGroups(loadOptions?.signal).catch(() => null),
        ]);
        setNotes(response.items);
        setBackendGroups(response.groups);
        if (catalogResp) {
          setGroupCatalog(catalogResp.items);
        }
        const resolvedTags =
          response.tags !== undefined
            ? response.tags
            : response.items.flatMap((item) => item.tags);
        setBackendTags(resolvedTags);

        if (loadOptions?.keepEditor) {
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
            groupName: groupFilter ?? DEFAULT_GROUP_NAME,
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
    const normalizedGroup = normalizeGroupName(draft.groupName) || DEFAULT_GROUP_NAME;
    const normalizedTags = dedupeNormalizedTags(draft.tags);

    if (isNewDraft || activeNote === null) {
      const defaultDraftGroup = selectedGroup ?? DEFAULT_GROUP_NAME;
      return (
        draft.title.trim().length > 0 ||
        draft.content.trim().length > 0 ||
        normalizedTags.length > 0 ||
        normalizedGroup !== defaultDraftGroup
      );
    }

    return (
      draft.title.trim() !== activeNote.title ||
      normalizedGroup !== activeNote.group_name ||
      !sameStringArray(normalizedTags, activeNote.tags) ||
      draft.content !== activeNote.content
    );
  }, [activeNote, draft, isNewDraft, selectedGroup]);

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
      groupName: selectedGroup ?? DEFAULT_GROUP_NAME,
    });
    setError(null);
    setFeedback(null);
  }, [selectedGroup]);

  const setSelectedGroup = useCallback((group: string | null) => {
    setSelectedGroupState(group);
    setFeedback(null);
  }, []);

  const registerTag = useCallback(
    (rawTag: string): string => {
      const normalized = normalizeTagName(rawTag);
      if (!normalized) {
        return "";
      }

      const existing = findCanonicalMatch(availableTags, normalized);
      if (existing) {
        return existing;
      }

      setSessionTags((current) => {
        if (findCanonicalMatch(current, normalized)) {
          return current;
        }
        return [...current, normalized];
      });
      return normalized;
    },
    [availableTags],
  );

  const updateDraft = useCallback((patch: Partial<NoteDraft>) => {
    setDraft((current) => ({ ...current, ...patch }));
  }, []);

  const saveNote = useCallback(
    async (overrides?: { tags?: string[] }) => {
      const cleanedTitle = draft.title.trim();
      if (cleanedTitle.length === 0) {
        setError("Note title cannot be empty.");
        return;
      }

      const cleanedGroup = normalizeGroupName(draft.groupName) || DEFAULT_GROUP_NAME;
      const cleanedTags = dedupeNormalizedTags(overrides?.tags ?? draft.tags);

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
    },
    [activeNote, draft, isNewDraft, loadNotes, selectedGroup],
  );

  const changeCategory = useCallback(
    async (groupName: string) => {
      const nextGroup = normalizeGroupName(groupName) || DEFAULT_GROUP_NAME;
      if (isNewDraft || activeNote === null) {
        updateDraft({ groupName: nextGroup });
        return;
      }
      if (nextGroup === activeNote.group_name) {
        return;
      }

      setIsSaving(true);
      setError(null);
      setFeedback(null);

      try {
        // Only the category is sent, so unsaved title, tag or content edits stay in the draft.
        const saved = await updateNote(activeNote.id, { group_name: nextGroup });
        if (activeNoteIdRef.current === saved.id) {
          setActiveNote(saved);
          updateDraft({ groupName: saved.group_name });
        }
        await loadNotes(selectedGroup, { keepEditor: true });
        setFeedback(`Category saved: ${saved.group_name}.`);
      } catch (err) {
        const message = err instanceof Error ? err.message : "Failed to save category.";
        setError(message);
      } finally {
        setIsSaving(false);
      }
    },
    [activeNote, isNewDraft, loadNotes, selectedGroup, updateDraft],
  );

  const removeNote = useCallback(
    async (note: Note) => {
      setIsDeleting(true);
      setError(null);
      setFeedback(null);

      try {
        await deleteNote(note.id);
        // Deleting a note that is not open must not replace what is being edited.
        await loadNotes(selectedGroup, { keepEditor: activeNoteIdRef.current !== note.id });
        setFeedback(`Deleted "${note.title}".`);
      } catch (err) {
        const message = err instanceof Error ? err.message : "Failed to delete note.";
        setError(message);
      } finally {
        setIsDeleting(false);
      }
    },
    [loadNotes, selectedGroup],
  );

  const importFile = useCallback(
    async (file: File, groupName: string) => {
      setIsImporting(true);
      setError(null);
      setFeedback(null);

      try {
        const result = await importDocument({
          file,
          groupName: normalizeGroupName(groupName) || DEFAULT_GROUP_NAME,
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
        keepEditor: isNewDraft,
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
      keepEditor: isNewDraft,
    });
  }, [activeNote?.id, isNewDraft, loadNotes, selectedGroup]);

  const dismissBanner = useCallback(() => {
    setError(null);
    setFeedback(null);
  }, []);

  return {
    notes,
    groups,
    groupCatalog,
    availableTags,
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
    registerTag,
    updateDraft,
    saveNote,
    changeCategory,
    removeNote,
    importFile,
    indexActiveNote,
    reindexAll,
    refresh,
    dismissBanner,
  };
}
