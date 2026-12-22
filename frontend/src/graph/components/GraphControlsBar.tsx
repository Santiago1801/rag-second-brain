import type { GraphQueryFilters } from "../../shared/types/graph";
import { DEFAULT_GRAPH_FILTERS } from "../services/graphService";
import { getGroupColor } from "../utils/groupColors";

interface GraphControlsBarProps {
  filters: GraphQueryFilters;
  groups: ReadonlyArray<string>;
  /** Groups with at least one visible note, listed in the color legend. */
  visibleGroups: ReadonlyArray<string>;
  groupColors: Readonly<Record<string, string>>;
  tags: ReadonlyArray<string>;
  nodeCount: number;
  explicitEdgeCount: number;
  semanticEdgeCount: number;
  isLoading: boolean;
  onChangeSearch: (value: string) => void;
  onChangeGroup: (value: string) => void;
  onChangeTag: (value: string) => void;
  onChangeSemanticThreshold: (value: number) => void;
  onChangeIncludeExplicit: (checked: boolean) => void;
  onChangeIncludeSemantic: (checked: boolean) => void;
  onChangeIncludeGroupEdges: (checked: boolean) => void;
  onResetFilters: () => void;
}

export function GraphControlsBar({
  filters,
  groups,
  visibleGroups,
  groupColors,
  tags,
  nodeCount,
  explicitEdgeCount,
  semanticEdgeCount,
  isLoading,
  onChangeSearch,
  onChangeGroup,
  onChangeTag,
  onChangeSemanticThreshold,
  onChangeIncludeExplicit,
  onChangeIncludeSemantic,
  onChangeIncludeGroupEdges,
  onResetFilters,
}: GraphControlsBarProps) {
  const hasActiveFilters =
    filters.search.trim().length > 0 ||
    filters.group.length > 0 ||
    filters.tag.length > 0 ||
    !filters.includeExplicit ||
    !filters.includeSemantic ||
    filters.includeGroupEdges ||
    Math.abs(filters.semanticThreshold - DEFAULT_GRAPH_FILTERS.semanticThreshold) > 0.001;

  return (
    <section className="graph-filters glass" aria-label="Knowledge graph filters">
      <div>
        <div className="graph-filters-header">
          <h1 className="panel-title">Filters</h1>
          {hasActiveFilters && (
            <button type="button" className="link-btn" onClick={onResetFilters}>
              Reset
            </button>
          )}
        </div>
        <p className="muted graph-stats" aria-live="polite">
          {isLoading
            ? "Updating..."
            : `${nodeCount} nodes, ${explicitEdgeCount} explicit, ${semanticEdgeCount} semantic`}
        </p>
      </div>

      <input
        type="search"
        className="text-input text-input-search"
        placeholder="Search"
        aria-label="Search by title, group, tag or excerpt"
        value={filters.search}
        onChange={(event) => onChangeSearch(event.target.value)}
      />

      <label className="field-group">
        <span className="field-label">Group</span>
        <select
          className="text-input"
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

      <label className="field-group">
        <span className="field-label">Tag</span>
        <select
          className="text-input"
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

      <label className="field-group">
        <span className="graph-slider-header">
          <span className="field-label">Similarity</span>
          <strong>{Math.round(filters.semanticThreshold * 100)}%</strong>
        </span>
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
      </label>

      <div role="group" aria-label="Visible connections">
        <label className="graph-toggle">
          <input
            type="checkbox"
            checked={filters.includeExplicit}
            onChange={(event) => onChangeIncludeExplicit(event.target.checked)}
          />
          <span className="graph-line-sample" aria-hidden="true" />
          <span>Explicit</span>
        </label>
        <label className="graph-toggle">
          <input
            type="checkbox"
            checked={filters.includeSemantic}
            onChange={(event) => onChangeIncludeSemantic(event.target.checked)}
          />
          <span className="graph-line-sample graph-line-dashed" aria-hidden="true" />
          <span>Semantic</span>
        </label>
        <label className="graph-toggle">
          <input
            type="checkbox"
            checked={filters.includeGroupEdges}
            disabled={!filters.includeExplicit}
            onChange={(event) => onChangeIncludeGroupEdges(event.target.checked)}
          />
          <span>Same group</span>
        </label>
      </div>

      {visibleGroups.length > 0 && (
        <ul className="graph-legend" aria-label="Group colors">
          {visibleGroups.map((group) => (
            <li key={group}>
              <span
                className="group-color-dot"
                style={{ backgroundColor: getGroupColor(group, groupColors) }}
              />
              {group}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
