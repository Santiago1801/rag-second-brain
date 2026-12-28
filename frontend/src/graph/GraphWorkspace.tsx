import { useMemo } from "react";

import { HeaderAction } from "../shared/components/AppShell";
import { Banner } from "../shared/components/Banner";
import { useMediaQuery } from "../shared/hooks/useMediaQuery";
import { GraphControlsBar } from "./components/GraphControlsBar";
import { GraphNodeInspector } from "./components/GraphNodeInspector";
import { NeuralGraphCanvas, type CanvasInsets } from "./components/NeuralGraphCanvas";
import { useKnowledgeGraph } from "./hooks/useKnowledgeGraph";

interface GraphWorkspaceProps {
  onOpenDocument: (documentId: string) => void;
  onStartStudyFromGraph: (documentIds: string[]) => void;
}

/** Area covered by the header and the floating panels (see styles/graph.css). */
const PANEL_INSETS: CanvasInsets = { left: 290, right: 340, top: 80, bottom: 20 };

export function GraphWorkspace({
  onOpenDocument,
  onStartStudyFromGraph,
}: GraphWorkspaceProps) {
  const state = useKnowledgeGraph();
  const nodes = useMemo(() => state.graph?.nodes ?? [], [state.graph]);
  const edges = useMemo(() => state.graph?.edges ?? [], [state.graph]);
  const visibleGroups = useMemo(
    () => Array.from(new Set(nodes.map((node) => node.group_name))).sort(),
    [nodes],
  );
  const hasFloatingPanels = useMediaQuery("(min-width: 1001px)");

  return (
    <div className="graph-workspace">
      <HeaderAction>
        <button
          type="button"
          className="btn-secondary btn-glass"
          onClick={() => void state.rebuildSemanticLinks()}
          disabled={state.isRebuilding}
          title="Recalculate the semantic similarity between all notes"
        >
          {state.isRebuilding ? "Recalculating..." : "Recalculate links"}
        </button>
      </HeaderAction>

      {state.isLoading && !state.graph ? (
        <div className="graph-canvas-stage graph-empty-state" role="status">
          <p className="muted">Loading graph...</p>
        </div>
      ) : (
        <NeuralGraphCanvas
          nodes={nodes}
          edges={edges}
          groupColors={state.groupColors}
          selectedNodeId={state.selectedNodeId}
          onSelectNode={state.setSelectedNodeId}
          insets={hasFloatingPanels ? PANEL_INSETS : undefined}
        />
      )}

      <GraphControlsBar
        filters={state.filters}
        groups={state.graph?.groups ?? []}
        visibleGroups={visibleGroups}
        groupColors={state.groupColors}
        tags={state.graph?.tags ?? []}
        nodeCount={nodes.length}
        explicitEdgeCount={state.graph?.total_explicit_edges ?? 0}
        semanticEdgeCount={state.graph?.total_semantic_edges ?? 0}
        isLoading={state.isLoading}
        onChangeSearch={state.setSearch}
        onChangeGroup={state.setGroup}
        onChangeTag={state.setTag}
        onChangeSemanticThreshold={state.setSemanticThreshold}
        onChangeIncludeExplicit={state.setIncludeExplicit}
        onChangeIncludeSemantic={state.setIncludeSemantic}
        onChangeIncludeGroupEdges={state.setIncludeGroupEdges}
        onResetFilters={state.resetFilters}
      />

      {state.selectedNode && (
        <GraphNodeInspector
          selectedNode={state.selectedNode}
          allNodes={nodes}
          allEdges={edges}
          groupColors={state.groupColors}
          onSelectNode={state.setSelectedNodeId}
          onOpenDocument={onOpenDocument}
          onStartStudy={onStartStudyFromGraph}
        />
      )}

      <div className="floating-banners">
        <Banner kind="error" message={state.error} onDismiss={state.dismissError} />
        <Banner kind="success" message={state.notice} onDismiss={state.dismissNotice} />
      </div>
    </div>
  );
}
