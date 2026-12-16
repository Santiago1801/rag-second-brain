import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D, {
  type ForceGraphMethods,
  type LinkObject,
  type NodeObject,
} from "react-force-graph-2d";

import type { EdgeKind, GraphEdge, GraphNode } from "../../shared/types/graph";
import { buildGroupColorEntries, getGroupColor } from "../utils/groupColors";

interface CanvasNodeData {
  id: string;
  title: string;
  group_name: string;
  connection_count: number;
  indexing_status: string;
  source_type: string;
}

interface CanvasLinkData {
  source_id: string;
  target_id: string;
  kind: EdgeKind;
  weight: number;
  label: string;
  is_semantic: boolean;
}

type CanvasNodeObject = NodeObject<CanvasNodeData>;
type CanvasLinkObject = LinkObject<CanvasNodeData, CanvasLinkData>;

interface NeuralGraphCanvasProps {
  nodes: ReadonlyArray<GraphNode>;
  edges: ReadonlyArray<GraphEdge>;
  groups: ReadonlyArray<string>;
  groupColors?: Readonly<Record<string, string>>;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string | null) => void;
}

function getEndpointId(endpoint: string | number | CanvasNodeObject | undefined): string {
  if (typeof endpoint === "string") {
    return endpoint;
  }
  if (typeof endpoint === "number") {
    return String(endpoint);
  }
  if (endpoint && typeof endpoint.id === "string") {
    return endpoint.id;
  }
  if (endpoint && typeof endpoint.id === "number") {
    return String(endpoint.id);
  }
  return "";
}

function computeNodeRadius(connectionCount: number): number {
  return 5.5 + Math.min(connectionCount, 10) * 1.15;
}

function getEdgeStrokeColor(kind: EdgeKind, isHighlighted: boolean, isDimmed: boolean): string {
  if (isDimmed) {
    return "rgba(147, 163, 181, 0.14)";
  }
  switch (kind) {
    case "wikilink":
      return isHighlighted ? "rgba(96, 172, 255, 0.98)" : "rgba(76, 154, 255, 0.82)";
    case "shared_tag":
      return isHighlighted ? "rgba(86, 211, 154, 0.92)" : "rgba(86, 211, 154, 0.58)";
    case "same_group":
      return isHighlighted ? "rgba(147, 163, 181, 0.68)" : "rgba(147, 163, 181, 0.36)";
    case "semantic":
      return isHighlighted ? "rgba(216, 180, 254, 0.96)" : "rgba(192, 132, 252, 0.72)";
  }
}

export function NeuralGraphCanvas({
  nodes,
  edges,
  groups,
  groupColors,
  selectedNodeId,
  onSelectNode,
}: NeuralGraphCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const graphRef = useRef<ForceGraphMethods<CanvasNodeObject, CanvasLinkObject> | undefined>(
    undefined,
  );
  const hasFittedRef = useRef<boolean>(false);
  const [dimensions, setDimensions] = useState<{ width: number; height: number }>({
    width: 720,
    height: 540,
  });
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);

  const nodeIdsKey = useMemo(
    () =>
      nodes
        .map((node) => node.id)
        .sort()
        .join("|"),
    [nodes],
  );

  useEffect(() => {
    hasFittedRef.current = false;
  }, [nodeIdsKey]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) {
      return;
    }

    const updateSize = () => {
      const rect = container.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        setDimensions({
          width: Math.floor(rect.width),
          height: Math.floor(rect.height),
        });
      }
    };

    updateSize();
    const observer = new ResizeObserver(() => updateSize());
    observer.observe(container);

    return () => observer.disconnect();
  }, []);

  // Clone node and link objects because d3-force mutates coordinates and endpoint refs in place.
  const graphData = useMemo(() => {
    const canvasNodes: CanvasNodeObject[] = nodes.map((node) => ({
      id: node.id,
      title: node.title,
      group_name: node.group_name,
      connection_count: node.connection_count,
      indexing_status: node.indexing_status,
      source_type: node.source_type,
    }));

    const canvasLinks: CanvasLinkObject[] = edges.map((edge) => ({
      source: edge.source_id,
      target: edge.target_id,
      source_id: edge.source_id,
      target_id: edge.target_id,
      kind: edge.kind,
      weight: edge.weight,
      label: edge.label,
      is_semantic: edge.is_semantic,
    }));

    return {
      nodes: canvasNodes,
      links: canvasLinks,
    };
  }, [nodes, edges]);

  const activeFocusId = hoveredNodeId ?? selectedNodeId;

  const neighborIds = useMemo(() => {
    const related = new Set<string>();
    if (!activeFocusId) {
      return related;
    }
    related.add(activeFocusId);
    for (const edge of edges) {
      if (edge.source_id === activeFocusId) {
        related.add(edge.target_id);
      } else if (edge.target_id === activeFocusId) {
        related.add(edge.source_id);
      }
    }
    return related;
  }, [activeFocusId, edges]);

  const visibleGroups = useMemo(() => {
    const used = new Set(nodes.map((node) => node.group_name));
    const ordered = groups.filter((group) => used.has(group));
    return buildGroupColorEntries(ordered, groupColors);
  }, [groupColors, groups, nodes]);

  const handleFitView = useCallback(() => {
    graphRef.current?.zoomToFit(350, 48);
  }, []);

  const handleEngineStop = useCallback(() => {
    if (hasFittedRef.current) {
      return;
    }
    if (nodes.length > 0 && nodes.length <= 120) {
      hasFittedRef.current = true;
      graphRef.current?.zoomToFit(250, 48);
    }
  }, [nodes.length]);

  const handleNodeClick = useCallback(
    (node: CanvasNodeObject) => {
      if (typeof node.id === "string") {
        onSelectNode(node.id);
      }
    },
    [onSelectNode],
  );

  const handleNodeHover = useCallback((node: CanvasNodeObject | null) => {
    setHoveredNodeId(node && typeof node.id === "string" ? node.id : null);
  }, []);

  const handleBackgroundClick = useCallback(() => {
    onSelectNode(null);
  }, [onSelectNode]);

  const paintNode = useCallback(
    (node: CanvasNodeObject, ctx: CanvasRenderingContext2D, globalScale: number) => {
      const x = node.x ?? 0;
      const y = node.y ?? 0;
      const nodeId = typeof node.id === "string" ? node.id : "";
      const radius = computeNodeRadius(node.connection_count);
      const color = getGroupColor(node.group_name, groupColors);
      const isSelected = nodeId === selectedNodeId;
      const isHovered = nodeId === hoveredNodeId;
      const isDimmed = Boolean(activeFocusId) && !neighborIds.has(nodeId);

      ctx.save();
      ctx.globalAlpha = isDimmed ? 0.28 : 1.0;

      // Highlight halo for selected or hovered node
      if (isSelected || isHovered) {
        ctx.beginPath();
        ctx.arc(x, y, radius + 3.2 / Math.sqrt(globalScale), 0, 2 * Math.PI, false);
        ctx.fillStyle = isSelected ? "rgba(76, 154, 255, 0.32)" : "rgba(230, 237, 243, 0.22)";
        ctx.fill();
      }

      // Main node circle
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, 2 * Math.PI, false);
      ctx.fillStyle = color;
      ctx.fill();

      ctx.lineWidth = (isSelected ? 2.2 : isHovered ? 1.6 : 1.0) / Math.sqrt(globalScale);
      ctx.strokeStyle = isSelected ? "#ffffff" : isHovered ? "#e6edf3" : "#0f1419";
      ctx.stroke();

      // Label rendering (always visible for selected/hovered or sufficiently zoomed views)
      const showLabel = isSelected || isHovered || globalScale >= 0.85 || nodes.length <= 28;
      if (showLabel) {
        const fontSize = Math.max(9, Math.min(13, 11.5 / Math.sqrt(globalScale)));
        ctx.font = `${isSelected || isHovered ? "600 " : ""}${fontSize}px system-ui, -apple-system, sans-serif`;
        const labelText = node.title.length > 32 ? `${node.title.slice(0, 31)}…` : node.title;
        const textWidth = ctx.measureText(labelText).width;
        const paddingX = 4 / Math.sqrt(globalScale);
        const paddingY = 2 / Math.sqrt(globalScale);
        const labelY = y + radius + fontSize * 0.72 + 2;

        ctx.fillStyle = isSelected ? "rgba(15, 20, 25, 0.92)" : "rgba(15, 20, 25, 0.76)";
        ctx.fillRect(
          x - textWidth / 2 - paddingX,
          labelY - fontSize / 2 - paddingY,
          textWidth + paddingX * 2,
          fontSize + paddingY * 2,
        );

        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillStyle = isSelected ? "#ffffff" : "#e6edf3";
        ctx.fillText(labelText, x, labelY);
      }

      ctx.restore();
    },
    [activeFocusId, groupColors, hoveredNodeId, neighborIds, nodes.length, selectedNodeId],
  );

  const paintNodePointerArea = useCallback(
    (node: CanvasNodeObject, paintColor: string, ctx: CanvasRenderingContext2D) => {
      const x = node.x ?? 0;
      const y = node.y ?? 0;
      const hitRadius = computeNodeRadius(node.connection_count) + 4;
      ctx.fillStyle = paintColor;
      ctx.beginPath();
      ctx.arc(x, y, hitRadius, 0, 2 * Math.PI, false);
      ctx.fill();
    },
    [],
  );

  const resolveLinkColor = useCallback(
    (link: CanvasLinkObject) => {
      const src = getEndpointId(link.source) || link.source_id;
      const tgt = getEndpointId(link.target) || link.target_id;
      const isHighlighted = Boolean(activeFocusId) && (src === activeFocusId || tgt === activeFocusId);
      const isDimmed = Boolean(activeFocusId) && !isHighlighted;
      return getEdgeStrokeColor(link.kind, isHighlighted, isDimmed);
    },
    [activeFocusId],
  );

  const resolveLinkWidth = useCallback(
    (link: CanvasLinkObject) => {
      const src = getEndpointId(link.source) || link.source_id;
      const tgt = getEndpointId(link.target) || link.target_id;
      const isHighlighted = Boolean(activeFocusId) && (src === activeFocusId || tgt === activeFocusId);
      const baseWidth =
        link.kind === "wikilink"
          ? 2.1
          : link.is_semantic
            ? 1.1 + link.weight * 1.4
            : 1.2 + link.weight * 0.9;
      return isHighlighted ? baseWidth + 0.9 : baseWidth;
    },
    [activeFocusId],
  );

  const resolveLinkLineDash = useCallback(
    (link: CanvasLinkObject): number[] | null => (link.is_semantic ? [5, 4] : null),
    [],
  );

  const resolveLinkLabel = useCallback((link: CanvasLinkObject) => link.label, []);

  return (
    <div className="graph-canvas-stage" ref={containerRef}>
      {nodes.length === 0 ? (
        <div className="graph-empty-state">
          <h2>No nodes to display</h2>
          <p className="muted">
            Create or import notes, or loosen the active group, tag, or search filters to explore
            your knowledge network.
          </p>
        </div>
      ) : (
        <>
          <ForceGraph2D<CanvasNodeData, CanvasLinkData>
            ref={graphRef}
            width={dimensions.width}
            height={dimensions.height}
            graphData={graphData}
            backgroundColor="#0b1016"
            nodeId="id"
            nodeCanvasObject={paintNode}
            nodePointerAreaPaint={paintNodePointerArea}
            linkColor={resolveLinkColor}
            linkWidth={resolveLinkWidth}
            linkLineDash={resolveLinkLineDash}
            linkLabel={resolveLinkLabel}
            linkHoverPrecision={6}
            cooldownTicks={140}
            d3VelocityDecay={0.32}
            onNodeClick={handleNodeClick}
            onNodeHover={handleNodeHover}
            onBackgroundClick={handleBackgroundClick}
            onEngineStop={handleEngineStop}
          />

          <div className="graph-canvas-toolbar">
            <button type="button" className="btn-secondary btn-sm" onClick={handleFitView}>
              Fit View
            </button>
          </div>

          <div className="graph-legend" aria-label="Graph legend">
            <div className="graph-legend-section">
              <span className="graph-legend-heading">Connections</span>
              <div className="graph-legend-row">
                <span className="graph-line-sample graph-line-solid" />
                <span>Explicit (wikilink / tag / group)</span>
              </div>
              <div className="graph-legend-row">
                <span className="graph-line-sample graph-line-dashed" />
                <span>Semantic similarity</span>
              </div>
            </div>

            {visibleGroups.length > 0 && (
              <div className="graph-legend-section">
                <span className="graph-legend-heading">Groups</span>
                <div className="graph-legend-groups">
                  {visibleGroups.map((entry) => (
                    <span key={entry.group} className="graph-legend-group-item">
                      <span
                        className="graph-color-dot"
                        style={{ backgroundColor: entry.color }}
                      />
                      <span>{entry.group}</span>
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
