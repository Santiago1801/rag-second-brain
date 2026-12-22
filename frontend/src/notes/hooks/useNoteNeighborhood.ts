import { useEffect, useMemo, useState } from "react";

import { DEFAULT_GRAPH_FILTERS, fetchKnowledgeGraph } from "../../graph/services/graphService";
import type { KnowledgeGraph } from "../../shared/types/graph";
import { selectNeighborhood, type NoteNeighborhood } from "../utils/neighborhood";

export interface NoteNeighborhoodState {
  neighborhood: NoteNeighborhood | null;
  isLoading: boolean;
  error: string | null;
}

export function useNoteNeighborhood(noteId: string): NoteNeighborhoodState {
  const [graph, setGraph] = useState<KnowledgeGraph | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchKnowledgeGraph(DEFAULT_GRAPH_FILTERS, controller.signal)
      .then(setGraph)
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setError(err instanceof Error ? err.message : "Failed to load note connections.");
      });
    return () => controller.abort();
  }, []);

  const neighborhood = useMemo(
    () => (graph ? selectNeighborhood(graph, noteId) : null),
    [graph, noteId],
  );

  return { neighborhood, isLoading: graph === null && error === null, error };
}
