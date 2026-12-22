import type { GraphEdge, GraphNode, KnowledgeGraph } from "../../shared/types/graph";

export interface NoteNeighborhood {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

/** Keeps a note, the notes directly connected to it and the edges between them. */
export function selectNeighborhood(graph: KnowledgeGraph, noteId: string): NoteNeighborhood {
  const visibleIds = new Set<string>([noteId]);
  for (const edge of graph.edges) {
    if (edge.source_id === noteId) {
      visibleIds.add(edge.target_id);
    } else if (edge.target_id === noteId) {
      visibleIds.add(edge.source_id);
    }
  }
  return {
    nodes: graph.nodes.filter((node) => visibleIds.has(node.id)),
    edges: graph.edges.filter(
      (edge) => visibleIds.has(edge.source_id) && visibleIds.has(edge.target_id),
    ),
  };
}
