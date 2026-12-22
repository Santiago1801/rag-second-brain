import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D, {
  type ForceGraphMethods,
  type LinkObject,
  type NodeObject,
} from "react-force-graph-2d";

import type { EdgeKind, GraphEdge, GraphNode } from "../../shared/types/graph";
import { getGroupColor } from "../utils/groupColors";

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
  groupColors?: Readonly<Record<string, string>>;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string | null) => void;
  /** Space covered by floating panels, so the graph is fitted in the visible area. */
  insets?: CanvasInsets;
}

export interface CanvasInsets {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

const DEFAULT_INSETS: CanvasInsets = { left: 0, right: 0, top: 0, bottom: 0 };
const FIT_PADDING = 70;
const MAX_FIT_ZOOM = 1.9;
const LINK_DISTANCE = 95;
const NODE_REPULSION = -260;
/** Limits the push between unconnected notes, so isolated ones stay near the rest. */
const REPULSION_RANGE = 260;
const SELECTED_COLOR = "#ffd426";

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
  if (isHighlighted) {
    return "rgba(255, 212, 38, 0.92)";
  }
  if (isDimmed) {
    return "rgba(226, 232, 245, 0.2)";
  }
  return kind === "same_group" ? "rgba(226, 232, 245, 0.32)" : "rgba(226, 232, 245, 0.62)";
}

export function NeuralGraphCanvas({
  nodes,
  edges,
  groupColors,
  selectedNodeId,
  onSelectNode,
  insets = DEFAULT_INSETS,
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

  const { left, right, top, bottom } = insets;

  const fitView = useCallback(
    (durationMs: number) => {
      const graph = graphRef.current;
      const bounds = graph?.getGraphBbox();
      if (!graph || !bounds) {
        return;
      }
      const freeWidth = Math.max(dimensions.width - left - right - 2 * FIT_PADDING, 80);
      const freeHeight = Math.max(dimensions.height - top - bottom - 2 * FIT_PADDING, 80);
      const graphWidth = Math.max(bounds.x[1] - bounds.x[0], 1);
      const graphHeight = Math.max(bounds.y[1] - bounds.y[0], 1);
      const zoom = Math.min(freeWidth / graphWidth, freeHeight / graphHeight, MAX_FIT_ZOOM);

      graph.zoom(zoom, durationMs);
      graph.centerAt(
        (bounds.x[0] + bounds.x[1]) / 2 - (left - right) / 2 / zoom,
        (bounds.y[0] + bounds.y[1]) / 2 - (top - bottom) / 2 / zoom,
        durationMs,
      );
    },
    [bottom, dimensions.height, dimensions.width, left, right, top],
  );

  const hasNodes = nodes.length > 0;
  useEffect(() => {
    const graph = graphRef.current;
    if (!hasNodes || !graph) {
      return;
    }
    graph.d3Force("link")?.distance(LINK_DISTANCE);
    graph.d3Force("charge")?.strength(NODE_REPULSION).distanceMax(REPULSION_RANGE);
    graph.d3ReheatSimulation();
  }, [hasNodes]);

  const handleEngineStop = useCallback(() => {
    if (hasFittedRef.current) {
      return;
    }
    if (nodes.length > 0 && nodes.length <= 120) {
      hasFittedRef.current = true;
      fitView(250);
    }
  }, [fitView, nodes.length]);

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
      const radius = computeNodeRadius(node.connection_count) * (nodeId === selectedNodeId ? 1.4 : 1);
      const isSelected = nodeId === selectedNodeId;
      const color = isSelected ? SELECTED_COLOR : getGroupColor(node.group_name, groupColors);
      const isHovered = nodeId === hoveredNodeId;
      const isDimmed = Boolean(activeFocusId) && !neighborIds.has(nodeId);

      ctx.save();
      ctx.globalAlpha = isDimmed ? 0.5 : 1.0;

      // Highlight halo for selected or hovered node
      if (isSelected || isHovered) {
        ctx.beginPath();
        ctx.arc(x, y, radius * (isSelected ? 1.32 : 1.2), 0, 2 * Math.PI, false);
        ctx.fillStyle = isSelected ? "rgba(255, 212, 38, 0.3)" : "rgba(245, 245, 247, 0.22)";
        ctx.fill();
      }

      // Main node circle
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, 2 * Math.PI, false);
      ctx.fillStyle = color;
      ctx.fill();

      // Label rendering (always visible for selected/hovered or sufficiently zoomed views)
      const showLabel = isSelected || isHovered || globalScale >= 0.85 || nodes.length <= 28;
      if (showLabel) {
        const fontSize = Math.max(9, Math.min(13, 11.5 / Math.sqrt(globalScale)));
        ctx.font = `${isSelected || isHovered ? "600 " : ""}${fontSize}px -apple-system, Inter, sans-serif`;
        const labelText = node.title.length > 32 ? `${node.title.slice(0, 31)}…` : node.title;
        const labelY = y + radius * (isSelected ? 1.32 : 1) + fontSize * 0.9 + 2;

        // Dark outline keeps the label readable over edges and stars.
        ctx.lineWidth = 4 / Math.sqrt(globalScale);
        ctx.lineJoin = "round";
        ctx.strokeStyle = "rgba(7, 8, 12, 0.88)";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.strokeText(labelText, x, labelY);
        ctx.fillStyle = "#f5f5f7";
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
          <h2>No notes to display</h2>
          <p className="muted">
            Create or import notes, or loosen the active filters.
          </p>
        </div>
      ) : (
        <>
          <ForceGraph2D<CanvasNodeData, CanvasLinkData>
            ref={graphRef}
            width={dimensions.width}
            height={dimensions.height}
            graphData={graphData}
            backgroundColor="rgba(0, 0, 0, 0)"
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

          <button
            type="button"
            className="btn-secondary btn-compact btn-glass graph-fit-btn"
            onClick={() => fitView(350)}
          >
            Fit view
          </button>
        </>
      )}
    </div>
  );
}
