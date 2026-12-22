import { getJson, postJson } from "../../shared/api/client";
import type {
  GraphQueryFilters,
  KnowledgeGraph,
  RebuildGraphResponse,
} from "../../shared/types/graph";

export const DEFAULT_GRAPH_FILTERS: Readonly<GraphQueryFilters> = {
  semanticThreshold: 0.72,
  group: "",
  tag: "",
  search: "",
  includeExplicit: true,
  includeSemantic: true,
  includeGroupEdges: false,
};

export function fetchKnowledgeGraph(
  filters: GraphQueryFilters,
  signal?: AbortSignal,
): Promise<KnowledgeGraph> {
  const params = new URLSearchParams();
  params.set("semantic_threshold", filters.semanticThreshold.toFixed(2));
  params.set("include_explicit", String(filters.includeExplicit));
  params.set("include_semantic", String(filters.includeSemantic));
  params.set("include_group_edges", String(filters.includeGroupEdges));

  const trimmedGroup = filters.group.trim();
  if (trimmedGroup.length > 0) {
    params.set("group", trimmedGroup);
  }

  const trimmedTag = filters.tag.trim();
  if (trimmedTag.length > 0) {
    params.set("tag", trimmedTag);
  }

  const trimmedSearch = filters.search.trim();
  if (trimmedSearch.length > 0) {
    params.set("search", trimmedSearch);
  }

  return getJson<KnowledgeGraph>(`/api/v1/graph?${params.toString()}`, signal);
}

export function rebuildSemanticGraph(signal?: AbortSignal): Promise<RebuildGraphResponse> {
  return postJson<RebuildGraphResponse, Record<string, never>>("/api/v1/graph/rebuild", {}, signal);
}
