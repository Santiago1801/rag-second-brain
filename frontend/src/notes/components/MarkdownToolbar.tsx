import type { MarkdownAction } from "../utils/markdownInsert";

export type EditorViewMode = "edit" | "split" | "preview";

interface MarkdownToolbarProps {
  viewMode: EditorViewMode;
  onChangeViewMode: (mode: EditorViewMode) => void;
  onInsert: (action: MarkdownAction) => void;
  disabled?: boolean;
}

interface ToolbarGroup {
  label: string;
  actions: ReadonlyArray<{ id: MarkdownAction; label: string; title: string }>;
}

const TOOLBAR_GROUPS: ReadonlyArray<ToolbarGroup> = [
  {
    label: "Headings",
    actions: [
      { id: "h1", label: "H1", title: "Insert Heading 1 (# )" },
      { id: "h2", label: "H2", title: "Insert Heading 2 (## )" },
      { id: "h3", label: "H3", title: "Insert Heading 3 (### )" },
    ],
  },
  {
    label: "Format",
    actions: [
      { id: "bold", label: "B", title: "Bold (**text**)" },
      { id: "italic", label: "I", title: "Italic (*text*)" },
      { id: "quote", label: "Quote", title: "Blockquote (> )" },
    ],
  },
  {
    label: "Lists",
    actions: [
      { id: "bulletList", label: "List", title: "Bullet list (- )" },
      { id: "checklist", label: "Tasks", title: "Checklist (- [ ] )" },
    ],
  },
  {
    label: "Code",
    actions: [
      { id: "inlineCode", label: "`Code`", title: "Inline code (`code`)" },
      { id: "codeBlock", label: "Block", title: "Fenced code block (```)" },
    ],
  },
  {
    label: "Structure",
    actions: [
      { id: "table", label: "Table", title: "Insert Markdown table" },
      { id: "callout", label: "Callout", title: "Insert highlighted callout" },
      { id: "wikilink", label: "[[Link]]", title: "Insert internal wikilink ([[Note]])" },
    ],
  },
];

const VIEW_MODES: ReadonlyArray<{ id: EditorViewMode; label: string }> = [
  { id: "edit", label: "Edit" },
  { id: "split", label: "Split" },
  { id: "preview", label: "Preview" },
];

export function MarkdownToolbar({
  viewMode,
  onChangeViewMode,
  onInsert,
  disabled = false,
}: MarkdownToolbarProps) {
  return (
    <div className="md-toolbar" role="toolbar" aria-label="Markdown formatting toolbar">
      <div className="md-toolbar-groups">
        {TOOLBAR_GROUPS.map((group) => (
          <div key={group.label} className="md-toolbar-group" aria-label={group.label}>
            {group.actions.map((action) => (
              <button
                key={action.id}
                type="button"
                className="md-tool-btn"
                title={action.title}
                disabled={disabled || viewMode === "preview"}
                onClick={() => onInsert(action.id)}
              >
                {action.label}
              </button>
            ))}
          </div>
        ))}
      </div>

      <div className="md-view-toggle" role="group" aria-label="Editor view mode">
        {VIEW_MODES.map((mode) => (
          <button
            key={mode.id}
            type="button"
            className={`md-view-btn ${viewMode === mode.id ? "md-view-btn-active" : ""}`}
            onClick={() => onChangeViewMode(mode.id)}
          >
            {mode.label}
          </button>
        ))}
      </div>
    </div>
  );
}
