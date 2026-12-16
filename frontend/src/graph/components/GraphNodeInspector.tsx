import type { EdgeKind, GraphEdge, GraphNode } from "../../shared/types/graph";
import { getGroupColor } from "../utils/groupColors";

interface NeighborConnection {
  edge: GraphEdge;
  neighbor: GraphNode;
}

interface GraphNodeInspectorProps {
  selectedNode: GraphNode | null;
  allNodes: ReadonlyArray<GraphNode>;
  allEdges: ReadonlyArray<GraphEdge>;
  groupColors?: Readonly<Record<string, string>>;
  onSelectNode: (nodeId: string | null) => void;
  onOpenDocument: (documentId: string) => void;
  onStartStudy: (documentIds: string[]) => void;
}

function formatEdgeKindLabel(kind: EdgeKind): string {
  switch (kind) {
    case "wikilink":
      return "Wikilink";
    case "shared_tag":
      return "Shared Tag";
    case "same_group":
      return "Same Group";
    case "semantic":
      return "Semantic";
  }
}

export function GraphNodeInspector({
  selectedNode,
  allNodes,
  allEdges,
  groupColors,
  onSelectNode,
  onOpenDocument,
  onStartStudy,
}: GraphNodeInspectorProps) {
  if (!selectedNode) {
    return (
      <aside className="graph-inspector graph-inspector-empty" aria-label="Node inspector">
        <h2>Node Inspector</h2>
        <p className="muted">
          Click any node in the graph to inspect its metadata, explore explicit{" "}
          <code>[[wikilinks]]</code> and semantic similarity connections, or launch an active
          learning session directly from a topic cluster.
        </p>
        <div className="graph-inspector-hints">
          <div className="graph-hint-item">
            <span className="graph-line-sample graph-line-solid" />
            <span>
              <strong>Solid edges</strong> connect explicit <code>[[wikilinks]]</code>, shared tags,
              or same-group links.
            </span>
          </div>
          <div className="graph-hint-item">
            <span className="graph-line-sample graph-line-dashed" />
            <span>
              <strong>Dashed edges</strong> reveal semantic similarity computed from document
              embedding centroids.
            </span>
          </div>
        </div>
      </aside>
    );
  }

  const nodeById = new Map<string, GraphNode>();
  for (const node of allNodes) {
    nodeById.set(node.id, node);
  }

  const explicitConnections: NeighborConnection[] = [];
  const semanticConnections: NeighborConnection[] = [];
  const connectedNeighborIds = new Set<string>();

  for (const edge of allEdges) {
    let neighborId: string | null = null;
    if (edge.source_id === selectedNode.id) {
      neighborId = edge.target_id;
    } else if (edge.target_id === selectedNode.id) {
      neighborId = edge.source_id;
    }
    if (!neighborId) {
      continue;
    }
    const neighbor = nodeById.get(neighborId);
    if (!neighbor) {
      continue;
    }
    connectedNeighborIds.add(neighbor.id);
    if (edge.is_semantic) {
      semanticConnections.push({ edge, neighbor });
    } else {
      explicitConnections.push({ edge, neighbor });
    }
  }

  explicitConnections.sort((a, b) => b.edge.weight - a.edge.weight);
  semanticConnections.sort((a, b) => b.edge.weight - a.edge.weight);

  const clusterIds = [selectedNode.id, ...Array.from(connectedNeighborIds)];
  const groupColor = getGroupColor(selectedNode.group_name, groupColors);

  return (
    <aside className="graph-inspector" aria-label="Selected node details">
      <div className="graph-inspector-header">
        <div className="graph-inspector-badges">
          <span className="graph-group-pill">
            <span className="graph-color-dot" style={{ backgroundColor: groupColor }} />
            {selectedNode.group_name}
          </span>
          <span className="badge graph-meta-badge">{selectedNode.source_type}</span>
          <span
            className={`badge ${
              selectedNode.indexing_status === "indexed" ? "badge-ok" : "badge-warn"
            }`}
          >
            {selectedNode.indexing_status}
          </span>
        </div>
        <button
          type="button"
          className="alert-close"
          onClick={() => onSelectNode(null)}
          aria-label="Close inspector"
        >
          x
        </button>
      </div>

      <h2 className="graph-inspector-title">{selectedNode.title}</h2>
      <p className="graph-inspector-path">
        <code>{selectedNode.file_path}</code>
      </p>

      {selectedNode.tags.length > 0 && (
        <div className="graph-inspector-tags">
          {selectedNode.tags.map((tag) => (
            <span key={tag} className="tag-chip">
              #{tag}
            </span>
          ))}
        </div>
      )}

      {selectedNode.excerpt && <p className="graph-inspector-excerpt">{selectedNode.excerpt}</p>}

      <div className="graph-inspector-actions">
        <button
          type="button"
          className="btn-secondary btn-sm"
          onClick={() => onOpenDocument(selectedNode.id)}
        >
          Open Note
        </button>
        <button
          type="button"
          className="btn-primary btn-sm"
          onClick={() => onStartStudy([selectedNode.id])}
        >
          Study This Note
        </button>
        <button
          type="button"
          className="btn-primary btn-sm graph-cluster-btn"
          disabled={connectedNeighborIds.size === 0}
          onClick={() => onStartStudy(clusterIds)}
          title={
            connectedNeighborIds.size === 0
              ? "This node has no visible connected neighbors."
              : `Launch Learning Mode with ${clusterIds.length} documents in this cluster`
          }
        >
          Study This Cluster ({clusterIds.length})
        </button>
      </div>

      <div className="graph-connections-section">
        <h3>Explicit Connections ({explicitConnections.length})</h3>
        {explicitConnections.length === 0 ? (
          <p className="muted graph-empty-sub">No visible explicit links for this node.</p>
        ) : (
          <ul className="graph-connection-list">
            {explicitConnections.map(({ edge, neighbor }, idx) => (
              <li key={`${edge.kind}-${neighbor.id}-${idx}`}>
                <button
                  type="button"
                  className="graph-connection-item"
                  onClick={() => onSelectNode(neighbor.id)}
                >
                  <span className="graph-connection-main">
                    <span
                      className="graph-color-dot"
                      style={{ backgroundColor: getGroupColor(neighbor.group_name, groupColors) }}
                    />
                    <span className="graph-connection-title">{neighbor.title}</span>
                  </span>
                  <span className="graph-connection-meta">
                    <span className="graph-edge-pill">{formatEdgeKindLabel(edge.kind)}</span>
                    <span className="graph-edge-label">{edge.label}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="graph-connections-section">
        <h3>Semantic Connections ({semanticConnections.length})</h3>
        {semanticConnections.length === 0 ? (
          <p className="muted graph-empty-sub">
            No semantic links above the active similarity threshold.
          </p>
        ) : (
          <ul className="graph-connection-list">
            {semanticConnections.map(({ edge, neighbor }) => (
              <li key={`semantic-${neighbor.id}`}>
                <button
                  type="button"
                  className="graph-connection-item"
                  onClick={() => onSelectNode(neighbor.id)}
                >
                  <span className="graph-connection-main">
                    <span
                      className="graph-color-dot"
                      style={{ backgroundColor: getGroupColor(neighbor.group_name, groupColors) }}
                    />
                    <span className="graph-connection-title">{neighbor.title}</span>
                  </span>
                  <span className="graph-connection-meta">
                    <span className="graph-edge-pill graph-edge-pill-semantic">
                      {Math.round(edge.weight * 100)}% similar
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </aside>
  );
}
