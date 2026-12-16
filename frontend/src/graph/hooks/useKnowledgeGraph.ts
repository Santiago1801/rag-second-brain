import { useCallback, useEffect, useState } from "react";

import { listGroups } from "../../shared/services/groupsService";
import type { GraphQueryFilters, KnowledgeGraph } from "../../shared/types/graph";
import { fetchKnowledgeGraph, rebuildSemanticGraph } from "../services/graphService";

const DEFAULT_FILTERS: GraphQueryFilters = {
  semanticThreshold: 0.72,
  group: "",
  tag: "",
  search: "",
  includeExplicit: true,
  includeSemantic: true,
  includeGroupEdges: false,
};

function getErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof Error && error.message.trim().length > 0) {
    return error.message;
  }
  return fallback;
}

export function useKnowledgeGraph() {
  const [graph, setGraph] = useState<KnowledgeGraph | null>(null);
  const [groupColors, setGroupColors] = useState<Record<string, string>>({});
  const [filters, setFilters] = useState<GraphQueryFilters>(DEFAULT_FILTERS);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isRebuilding, setIsRebuilding] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [refreshNonce, setRefreshNonce] = useState<number>(0);

  useEffect(() => {
    const controller = new AbortController();
    void listGroups(controller.signal)
      .then((response) => {
        const nextColors: Record<string, string> = {};
        for (const item of response.items) {
          if (item.color) {
            nextColors[item.name.trim().toLowerCase()] = item.color;
          }
        }
        setGroupColors(nextColors);
      })
      .catch(() => {
        // Fall back to deterministic group color palette if catalog request fails.
      });
    return () => controller.abort();
  }, [refreshNonce]);

  useEffect(() => {
    const controller = new AbortController();
    const delayMs = filters.search.trim().length > 0 ? 180 : 60;

    const timer = window.setTimeout(() => {
      setIsLoading(true);
      setError(null);
      void fetchKnowledgeGraph(filters, controller.signal)
        .then((data) => {
          setGraph(data);
          setSelectedNodeId((prev) =>
            prev && data.nodes.some((node) => node.id === prev) ? prev : null,
          );
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === "AbortError") {
            return;
          }
          setError(getErrorMessage(err, "Failed to load the knowledge graph."));
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setIsLoading(false);
          }
        });
    }, delayMs);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [filters, refreshNonce]);

  const setSearch = useCallback((search: string) => {
    setFilters((prev) => ({ ...prev, search }));
  }, []);

  const setGroup = useCallback((group: string) => {
    setFilters((prev) => ({ ...prev, group }));
  }, []);

  const setTag = useCallback((tag: string) => {
    setFilters((prev) => ({ ...prev, tag }));
  }, []);

  const setSemanticThreshold = useCallback((semanticThreshold: number) => {
    setFilters((prev) => ({ ...prev, semanticThreshold }));
  }, []);

  const setIncludeExplicit = useCallback((includeExplicit: boolean) => {
    setFilters((prev) => ({ ...prev, includeExplicit }));
  }, []);

  const setIncludeSemantic = useCallback((includeSemantic: boolean) => {
    setFilters((prev) => ({ ...prev, includeSemantic }));
  }, []);

  const setIncludeGroupEdges = useCallback((includeGroupEdges: boolean) => {
    setFilters((prev) => ({ ...prev, includeGroupEdges }));
  }, []);

  const resetFilters = useCallback(() => {
    setFilters(DEFAULT_FILTERS);
  }, []);

  const handleRebuildSemanticLinks = useCallback(async () => {
    setError(null);
    setNotice(null);
    setIsRebuilding(true);
    try {
      const result = await rebuildSemanticGraph();
      setNotice(
        `Semantic links recalculated: ${result.semantic_edges_cached} edge(s) cached across ${result.documents_with_vectors} indexed document(s).`,
      );
      setRefreshNonce((prev) => prev + 1);
    } catch (err) {
      setError(getErrorMessage(err, "Failed to recalculate semantic similarity links."));
    } finally {
      setIsRebuilding(false);
    }
  }, []);

  const selectedNode =
    selectedNodeId && graph
      ? (graph.nodes.find((node) => node.id === selectedNodeId) ?? null)
      : null;

  return {
    graph,
    groupColors,
    filters,
    selectedNodeId,
    selectedNode,
    isLoading,
    isRebuilding,
    error,
    notice,
    setSelectedNodeId,
    setSearch,
    setGroup,
    setTag,
    setSemanticThreshold,
    setIncludeExplicit,
    setIncludeSemantic,
    setIncludeGroupEdges,
    resetFilters,
    rebuildSemanticLinks: handleRebuildSemanticLinks,
    dismissError: () => setError(null),
    dismissNotice: () => setNotice(null),
  };
}
