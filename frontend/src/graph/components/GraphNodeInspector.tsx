import { Icon } from "../../shared/components/Icon";
import type { EdgeKind, GraphEdge, GraphNode } from "../../shared/types/graph";
import { getGroupColor } from "../utils/groupColors";

interface NeighborConnection {
  edge: GraphEdge;
  neighbor: GraphNode;
}

interface GraphNodeInspectorProps {
  selectedNode: GraphNode;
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
      return "Shared tag";
    case "same_group":
      return "Same group";
    case "semantic":
      return "Semantic";
  }
}

function describeConnection(edge: GraphEdge): string {
  if (edge.is_semantic) {
    return `${Math.round(edge.weight * 100)}% similar`;
  }
  const kind = formatEdgeKindLabel(edge.kind);
  return edge.label && edge.kind !== "wikilink" ? `${kind}: ${edge.label}` : kind;
}

interface ConnectionListProps {
  title: string;
  emptyMessage: string;
  connections: ReadonlyArray<NeighborConnection>;
  groupColors?: Readonly<Record<string, string>>;
  onSelectNode: (nodeId: string) => void;
}

function ConnectionList({
  title,
  emptyMessage,
  connections,
  groupColors,
  onSelectNode,
}: ConnectionListProps) {
  return (
    <section>
      <h3 className="field-label">
        {title} ({connections.length})
      </h3>
      {connections.length === 0 ? (
        <p className="muted graph-empty-sub">{emptyMessage}</p>
      ) : (
        <ul className="graph-connection-list">
          {connections.map(({ edge, neighbor }, index) => (
            <li key={`${edge.kind}-${neighbor.id}-${index}`}>
              <button
                type="button"
                className="graph-connection-item"
                onClick={() => onSelectNode(neighbor.id)}
              >
                <span
                  className="group-color-dot"
                  style={{ backgroundColor: getGroupColor(neighbor.group_name, groupColors) }}
                />
                <span className="graph-connection-title">{neighbor.title}</span>
                <span className="muted">{describeConnection(edge)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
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

  const details = [
    selectedNode.group_name,
    ...(selectedNode.source_type === "import" ? ["Import"] : []),
    selectedNode.indexing_status,
  ];

  return (
    <aside className="graph-inspector glass" aria-label="Selected note">
      <div className="graph-inspector-header">
        <span className="group-color-dot" style={{ backgroundColor: groupColor }} />
        <span className="muted">{details.join(" · ")}</span>
        <button
          type="button"
          className="icon-btn"
          onClick={() => onSelectNode(null)}
          aria-label="Close inspector"
        >
          <Icon name="close" />
        </button>
      </div>

      <h2 className="graph-inspector-title">{selectedNode.title}</h2>
      {selectedNode.tags.length > 0 && (
        <p className="muted">{selectedNode.tags.map((tag) => `#${tag}`).join("  ")}</p>
      )}
      {selectedNode.excerpt && <p className="graph-inspector-excerpt">{selectedNode.excerpt}</p>}
      <p className="muted graph-inspector-path">data/{selectedNode.file_path}</p>

      <div className="graph-inspector-actions">
        <button
          type="button"
          className="btn-primary"
          onClick={() => onOpenDocument(selectedNode.id)}
        >
          Open note
        </button>
        <button
          type="button"
          className="btn-secondary btn-compact"
          onClick={() => onStartStudy([selectedNode.id])}
        >
          Study note
        </button>
        <button
          type="button"
          className="btn-secondary btn-compact"
          disabled={connectedNeighborIds.size === 0}
          onClick={() => onStartStudy(clusterIds)}
          title={
            connectedNeighborIds.size === 0
              ? "This note has no visible connections"
              : `Study the ${clusterIds.length} notes in this cluster`
          }
        >
          Study cluster ({clusterIds.length})
        </button>
      </div>

      <ConnectionList
        title="Explicit connections"
        emptyMessage="No visible links for this note."
        connections={explicitConnections}
        groupColors={groupColors}
        onSelectNode={onSelectNode}
      />
      <ConnectionList
        title="Semantic connections"
        emptyMessage="None above the current similarity."
        connections={semanticConnections}
        groupColors={groupColors}
        onSelectNode={onSelectNode}
      />
    </aside>
  );
}
