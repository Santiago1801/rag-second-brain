import type { GraphQueryFilters } from "../../shared/types/graph";

interface GraphControlsBarProps {
  filters: GraphQueryFilters;
  groups: ReadonlyArray<string>;
  tags: ReadonlyArray<string>;
  nodeCount: number;
  explicitEdgeCount: number;
  semanticEdgeCount: number;
  isLoading: boolean;
  isRebuilding: boolean;
  onChangeSearch: (value: string) => void;
  onChangeGroup: (value: string) => void;
  onChangeTag: (value: string) => void;
  onChangeSemanticThreshold: (value: number) => void;
  onChangeIncludeExplicit: (checked: boolean) => void;
  onChangeIncludeSemantic: (checked: boolean) => void;
  onChangeIncludeGroupEdges: (checked: boolean) => void;
  onResetFilters: () => void;
  onRebuildSemanticLinks: () => void;
}

export function GraphControlsBar({
  filters,
  groups,
  tags,
  nodeCount,
  explicitEdgeCount,
  semanticEdgeCount,
  isLoading,
  isRebuilding,
  onChangeSearch,
  onChangeGroup,
  onChangeTag,
  onChangeSemanticThreshold,
  onChangeIncludeExplicit,
  onChangeIncludeSemantic,
  onChangeIncludeGroupEdges,
  onResetFilters,
  onRebuildSemanticLinks,
}: GraphControlsBarProps) {
  const hasActiveFilters =
    filters.search.trim().length > 0 ||
    filters.group.length > 0 ||
    filters.tag.length > 0 ||
    !filters.includeExplicit ||
    !filters.includeSemantic ||
    filters.includeGroupEdges ||
    Math.abs(filters.semanticThreshold - 0.72) > 0.001;

  return (
    <section className="graph-controls" aria-label="Knowledge graph controls">
      <div className="graph-controls-top">
        <div className="graph-title-block">
          <h1>Neural Knowledge Graph</h1>
          <div className="graph-stats" aria-live="polite">
            <span className="graph-stat-pill">{nodeCount} nodes</span>
            <span className="graph-stat-pill graph-stat-explicit">
              {explicitEdgeCount} explicit
            </span>
            <span className="graph-stat-pill graph-stat-semantic">
              {semanticEdgeCount} semantic
            </span>
            {isLoading && <span className="graph-stat-pill">Updating...</span>}
          </div>
        </div>

        <div className="graph-actions-row">
          {hasActiveFilters && (
            <button type="button" className="btn-secondary btn-sm" onClick={onResetFilters}>
              Reset Filters
            </button>
          )}
          <button
            type="button"
            className="btn-primary btn-sm"
            onClick={onRebuildSemanticLinks}
            disabled={isRebuilding}
          >
            {isRebuilding ? "Recalculating..." : "Recalculate Semantic Links"}
          </button>
        </div>
      </div>

      <div className="graph-controls-filters">
        <label className="graph-field graph-field-search">
          <span className="graph-field-label">Search</span>
          <input
            type="search"
            className="input"
            placeholder="Title, group, tag, or excerpt..."
            value={filters.search}
            onChange={(event) => onChangeSearch(event.target.value)}
          />
        </label>

        <label className="graph-field">
          <span className="graph-field-label">Group</span>
          <select
            className="input"
            value={filters.group}
            onChange={(event) => onChangeGroup(event.target.value)}
          >
            <option value="">All groups</option>
            {groups.map((group) => (
              <option key={group} value={group}>
                {group}
              </option>
            ))}
          </select>
        </label>

        <label className="graph-field">
          <span className="graph-field-label">Tag</span>
          <select
            className="input"
            value={filters.tag}
            onChange={(event) => onChangeTag(event.target.value)}
          >
            <option value="">All tags</option>
            {tags.map((tag) => (
              <option key={tag} value={tag}>
                #{tag}
              </option>
            ))}
          </select>
        </label>

        <div className="graph-field graph-field-slider">
          <div className="graph-slider-header">
            <span className="graph-field-label">Semantic Similarity Threshold</span>
            <strong className="graph-threshold-value">
              {filters.semanticThreshold.toFixed(2)} ({Math.round(filters.semanticThreshold * 100)}
              %)
            </strong>
          </div>
          <input
            type="range"
            min={0.45}
            max={0.95}
            step={0.01}
            value={filters.semanticThreshold}
            disabled={!filters.includeSemantic}
            onChange={(event) => onChangeSemanticThreshold(Number(event.target.value))}
            aria-label="Semantic similarity threshold"
          />
        </div>

        <div className="graph-toggles" role="group" aria-label="Visible edge layers">
          <label className="graph-toggle">
            <input
              type="checkbox"
              checked={filters.includeExplicit}
              onChange={(event) => onChangeIncludeExplicit(event.target.checked)}
            />
            <span>Explicit</span>
          </label>
          <label className="graph-toggle">
            <input
              type="checkbox"
              checked={filters.includeSemantic}
              onChange={(event) => onChangeIncludeSemantic(event.target.checked)}
            />
            <span>Semantic</span>
          </label>
          <label className="graph-toggle">
            <input
              type="checkbox"
              checked={filters.includeGroupEdges}
              disabled={!filters.includeExplicit}
              onChange={(event) => onChangeIncludeGroupEdges(event.target.checked)}
            />
            <span>Same-Group</span>
          </label>
        </div>
      </div>
    </section>
  );
}
