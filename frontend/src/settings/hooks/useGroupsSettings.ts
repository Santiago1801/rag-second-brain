import { useCallback, useEffect, useState } from "react";

import {
  createGroup,
  deleteGroup,
  listGroups,
  updateGroup,
} from "../../shared/services/groupsService";
import type {
  CreateGroupPayload,
  GroupCategory,
  UpdateGroupPayload,
} from "../../shared/types/group";

export interface UseGroupsSettingsState {
  groups: GroupCategory[];
  isLoading: boolean;
  isCreating: boolean;
  updatingId: string | null;
  deletingId: string | null;
  error: string | null;
  successMessage: string | null;
  createCategory: (payload: CreateGroupPayload) => Promise<boolean>;
  updateCategory: (groupId: string, payload: UpdateGroupPayload) => Promise<boolean>;
  deleteCategory: (groupId: string) => Promise<boolean>;
  reload: () => void;
  clearFeedback: () => void;
}

function sortGroups(items: GroupCategory[]): GroupCategory[] {
  return [...items].sort((a, b) => {
    if (a.is_default !== b.is_default) {
      return a.is_default ? -1 : 1;
    }
    return a.name.localeCompare(b.name, undefined, { sensitivity: "base" });
  });
}

export function useGroupsSettings(): UseGroupsSettingsState {
  const [groups, setGroups] = useState<GroupCategory[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isCreating, setIsCreating] = useState<boolean>(false);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState<number>(0);

  const reload = useCallback(() => {
    setReloadToken((prev) => prev + 1);
  }, []);

  const clearFeedback = useCallback(() => {
    setError(null);
    setSuccessMessage(null);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let isActive = true;

    async function load() {
      setIsLoading(true);
      setError(null);
      try {
        const response = await listGroups(controller.signal);
        if (!isActive) return;
        setGroups(sortGroups(response.items));
      } catch (err: unknown) {
        if (!isActive || (err instanceof DOMException && err.name === "AbortError")) {
          return;
        }
        setError(err instanceof Error ? err.message : "Could not load categories.");
      } finally {
        if (isActive) {
          setIsLoading(false);
        }
      }
    }

    void load();
    return () => {
      isActive = false;
      controller.abort();
    };
  }, [reloadToken]);

  const createCategory = useCallback(async (payload: CreateGroupPayload): Promise<boolean> => {
    setIsCreating(true);
    setError(null);
    setSuccessMessage(null);
    try {
      const created = await createGroup(payload);
      setGroups((prev) => sortGroups([...prev, created]));
      setSuccessMessage(`Category "${created.name}" created and synced across the workspace.`);
      return true;
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to create category.");
      return false;
    } finally {
      setIsCreating(false);
    }
  }, []);

  const updateCategory = useCallback(
    async (groupId: string, payload: UpdateGroupPayload): Promise<boolean> => {
      setUpdatingId(groupId);
      setError(null);
      setSuccessMessage(null);
      try {
        const updated = await updateGroup(groupId, payload);
        setGroups((prev) =>
          sortGroups(prev.map((item) => (item.id === updated.id ? updated : item))),
        );
        setSuccessMessage(`Category "${updated.name}" updated.`);
        return true;
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to update category.");
        return false;
      } finally {
        setUpdatingId(null);
      }
    },
    [],
  );

  const deleteCategory = useCallback(async (groupId: string): Promise<boolean> => {
    setDeletingId(groupId);
    setError(null);
    setSuccessMessage(null);
    try {
      const result = await deleteGroup(groupId);
      const response = await listGroups();
      setGroups(sortGroups(response.items));
      if (result.reassigned_documents > 0) {
        setSuccessMessage(
          `Category "${result.deleted_name}" deleted. ${result.reassigned_documents} document(s) were moved to "${result.fallback_group}".`,
        );
      } else {
        setSuccessMessage(`Category "${result.deleted_name}" deleted.`);
      }
      return true;
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete category.");
      return false;
    } finally {
      setDeletingId(null);
    }
  }, []);

  return {
    groups,
    isLoading,
    isCreating,
    updatingId,
    deletingId,
    error,
    successMessage,
    createCategory,
    updateCategory,
    deleteCategory,
    reload,
    clearFeedback,
  };
}
