export type EdgeKind = "wikilink" | "shared_tag" | "same_group" | "semantic";

export interface GraphNode {
  id: string;
  title: string;
  slug: string;
  group_name: string;
  tags: string[];
  source_type: string;
  indexing_status: string;
  connection_count: number;
  excerpt: string;
  file_path: string;
}

export interface GraphEdge {
  source_id: string;
  target_id: string;
  kind: EdgeKind;
  weight: number;
  label: string;
  is_semantic: boolean;
}

export interface KnowledgeGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
  groups: string[];
  tags: string[];
  semantic_threshold: number;
  total_explicit_edges: number;
  total_semantic_edges: number;
}

export interface RebuildGraphResponse {
  documents_with_vectors: number;
  semantic_edges_cached: number;
  cache_floor: number;
}

export interface GraphQueryFilters {
  semanticThreshold: number;
  group: string;
  tag: string;
  search: string;
  includeExplicit: boolean;
  includeSemantic: boolean;
  includeGroupEdges: boolean;
}
