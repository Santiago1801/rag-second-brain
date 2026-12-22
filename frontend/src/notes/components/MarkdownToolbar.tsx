import { Icon, type IconName } from "../../shared/components/Icon";
import { SegmentedControl } from "../../shared/components/SegmentedControl";
import type { MarkdownAction } from "../utils/markdownInsert";

export type EditorViewMode = "edit" | "split" | "preview";

interface MarkdownToolbarProps {
  viewMode: EditorViewMode;
  onChangeViewMode: (mode: EditorViewMode) => void;
  onInsert: (action: MarkdownAction) => void;
  disabled?: boolean;
}

interface ToolbarAction {
  id: MarkdownAction;
  title: string;
  icon?: IconName;
  label?: string;
}

interface ToolbarGroup {
  label: string;
  actions: ReadonlyArray<ToolbarAction>;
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
      { id: "quote", icon: "quote", title: "Blockquote (> )" },
    ],
  },
  {
    label: "Lists",
    actions: [
      { id: "bulletList", icon: "list", title: "Bullet list (- )" },
      { id: "checklist", icon: "checklist", title: "Checklist (- [ ] )" },
    ],
  },
  {
    label: "Code",
    actions: [
      { id: "inlineCode", icon: "code", title: "Inline code (`code`)" },
      { id: "codeBlock", icon: "code-block", title: "Fenced code block (```)" },
    ],
  },
  {
    label: "Structure",
    actions: [
      { id: "table", icon: "table", label: "Table", title: "Insert Markdown table" },
      { id: "callout", icon: "callout", label: "Callout", title: "Insert highlighted callout" },
      { id: "wikilink", icon: "link", label: "Link", title: "Link to another note ([[Note]])" },
    ],
  },
];

const VIEW_MODES: ReadonlyArray<{ value: EditorViewMode; label: string }> = [
  { value: "edit", label: "Edit" },
  { value: "split", label: "Split" },
  { value: "preview", label: "Preview" },
];

export function MarkdownToolbar({
  viewMode,
  onChangeViewMode,
  onInsert,
  disabled = false,
}: MarkdownToolbarProps) {
  return (
    <div className="md-toolbar-row">
      <div className="md-toolbar" role="toolbar" aria-label="Markdown formatting toolbar">
        {TOOLBAR_GROUPS.map((group) => (
          <div key={group.label} className="md-toolbar-group" role="group" aria-label={group.label}>
            {group.actions.map((action) => (
              <button
                key={action.id}
                type="button"
                className={`md-tool-btn md-tool-btn-${action.id}`}
                title={action.title}
                aria-label={action.title}
                disabled={disabled || viewMode === "preview"}
                onClick={() => onInsert(action.id)}
              >
                {action.icon && <Icon name={action.icon} />}
                {action.label}
              </button>
            ))}
          </div>
        ))}
      </div>

      <SegmentedControl
        label="Editor view mode"
        options={VIEW_MODES}
        value={viewMode}
        onChange={onChangeViewMode}
      />
    </div>
  );
}
