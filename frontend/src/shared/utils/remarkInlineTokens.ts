interface MarkdownNode {
  type: string;
  value?: string;
  url?: string;
  children?: MarkdownNode[];
}

const OPAQUE_NODE_TYPES: ReadonlySet<string> = new Set(["link", "linkReference"]);

function splitTextNode(
  node: MarkdownNode,
  pattern: RegExp,
  toLink: (match: RegExpMatchArray) => { url: string; label: string } | null,
): MarkdownNode[] {
  const text = node.value ?? "";
  const parts: MarkdownNode[] = [];
  let cursor = 0;

  for (const match of text.matchAll(pattern)) {
    const link = toLink(match);
    if (!link) {
      continue;
    }
    if (match.index > cursor) {
      parts.push({ type: "text", value: text.slice(cursor, match.index) });
    }
    parts.push({
      type: "link",
      url: link.url,
      children: [{ type: "text", value: link.label }],
    });
    cursor = match.index + match[0].length;
  }

  if (parts.length === 0) {
    return [node];
  }
  if (cursor < text.length) {
    parts.push({ type: "text", value: text.slice(cursor) });
  }
  return parts;
}

/**
 * Builds a remark plugin that turns inline tokens (`[1]`, `[[Note]]`) into links.
 * Code is never touched because its content is not stored in `text` nodes.
 */
export function createInlineTokenPlugin(
  pattern: RegExp,
  toLink: (match: RegExpMatchArray) => { url: string; label: string } | null,
) {
  const visit = (node: MarkdownNode): void => {
    if (!node.children || OPAQUE_NODE_TYPES.has(node.type)) {
      return;
    }
    node.children = node.children.flatMap((child) => {
      if (child.type === "text") {
        return splitTextNode(child, pattern, toLink);
      }
      visit(child);
      return [child];
    });
  };
  return () => visit;
}
