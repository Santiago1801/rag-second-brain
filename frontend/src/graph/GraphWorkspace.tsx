import { GraphControlsBar } from "./components/GraphControlsBar";
import { GraphNodeInspector } from "./components/GraphNodeInspector";
import { NeuralGraphCanvas } from "./components/NeuralGraphCanvas";
import { useKnowledgeGraph } from "./hooks/useKnowledgeGraph";

interface GraphWorkspaceProps {
  onOpenDocument: (documentId: string) => void;
  onStartStudyFromGraph: (documentIds: string[]) => void;
}

export function GraphWorkspace({
  onOpenDocument,
  onStartStudyFromGraph,
}: GraphWorkspaceProps) {
  const state = useKnowledgeGraph();

  return (
    <div className="graph-workspace">
      <GraphControlsBar
        filters={state.filters}
        groups={state.graph?.groups ?? []}
        tags={state.graph?.tags ?? []}
        nodeCount={state.graph?.nodes.length ?? 0}
        explicitEdgeCount={state.graph?.total_explicit_edges ?? 0}
        semanticEdgeCount={state.graph?.total_semantic_edges ?? 0}
        isLoading={state.isLoading}
        isRebuilding={state.isRebuilding}
        onChangeSearch={state.setSearch}
        onChangeGroup={state.setGroup}
        onChangeTag={state.setTag}
        onChangeSemanticThreshold={state.setSemanticThreshold}
        onChangeIncludeExplicit={state.setIncludeExplicit}
        onChangeIncludeSemantic={state.setIncludeSemantic}
        onChangeIncludeGroupEdges={state.setIncludeGroupEdges}
        onResetFilters={state.resetFilters}
        onRebuildSemanticLinks={() => void state.rebuildSemanticLinks()}
      />

      {state.error && (
        <div className="alert alert-error alert-dismissible graph-banner" role="alert">
          <span>{state.error}</span>
          <button
            type="button"
            className="alert-close"
            onClick={state.dismissError}
            aria-label="Dismiss error"
          >
            x
          </button>
        </div>
      )}

      {state.notice && (
        <div className="alert alert-success alert-dismissible graph-banner" role="status">
          <span>{state.notice}</span>
          <button
            type="button"
            className="alert-close"
            onClick={state.dismissNotice}
            aria-label="Dismiss notice"
          >
            x
          </button>
        </div>
      )}

      <div className="graph-body">
        <NeuralGraphCanvas
          nodes={state.graph?.nodes ?? []}
          edges={state.graph?.edges ?? []}
          groups={state.graph?.groups ?? []}
          groupColors={state.groupColors}
          selectedNodeId={state.selectedNodeId}
          onSelectNode={state.setSelectedNodeId}
        />

        <GraphNodeInspector
          selectedNode={state.selectedNode}
          allNodes={state.graph?.nodes ?? []}
          allEdges={state.graph?.edges ?? []}
          groupColors={state.groupColors}
          onSelectNode={state.setSelectedNodeId}
          onOpenDocument={onOpenDocument}
          onStartStudy={onStartStudyFromGraph}
        />
      </div>
    </div>
  );
}
