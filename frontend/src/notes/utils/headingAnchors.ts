interface HtmlNode {
  type: string;
  tagName?: string;
  value?: string;
  properties?: Record<string, unknown>;
  children?: HtmlNode[];
}

/** Keeps the ids of a document apart from the ones the application uses. */
const HEADING_ID_PREFIX = "heading-";
const HEADING_TAG = /^h[1-6]$/;

/** Same rules as GitHub, which most Markdown editors follow for tables of contents. */
export function slugifyHeading(text: string): string {
  return text
    .normalize("NFC")
    .trim()
    .toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}\p{Pc}\- ]/gu, "")
    .replace(/ /g, "-");
}

function safeDecode(value: string): string | null {
  try {
    return decodeURIComponent(value);
  } catch {
    return null;
  }
}

function toText(node: HtmlNode): string {
  return node.value ?? (node.children ?? []).map(toText).join("");
}

function visit(node: HtmlNode, visitor: (node: HtmlNode) => void): void {
  visitor(node);
  node.children?.forEach((child) => visit(child, visitor));
}

/** Rehype plugin: gives every heading an id and points `[text](#section)` links to it. */
export function rehypeHeadingAnchors() {
  return (tree: HtmlNode): void => {
    const slugs = new Set<string>();
    visit(tree, (node) => {
      if (!node.tagName || !HEADING_TAG.test(node.tagName)) {
        return;
      }
      const base = slugifyHeading(toText(node));
      let slug = base;
      for (let repeat = 1; slugs.has(slug); repeat += 1) {
        slug = `${base}-${repeat}`;
      }
      slugs.add(slug);
      node.properties = { ...node.properties, id: `${HEADING_ID_PREFIX}${slug}` };
    });

    visit(tree, (node) => {
      const href = node.properties?.href;
      if (node.tagName !== "a" || typeof href !== "string" || !href.startsWith("#")) {
        return;
      }
      const slug = slugifyHeading(safeDecode(href.slice(1)) ?? "");
      if (slug.length > 0 && slugs.has(slug)) {
        node.properties = {
          ...node.properties,
          href: `#${encodeURIComponent(`${HEADING_ID_PREFIX}${slug}`)}`,
        };
      }
    });
  };
}

/** The id a link inside the same document points to, or null for any other link. */
export function findAnchorTarget(href: string | undefined): string | null {
  return href?.startsWith("#") ? safeDecode(href.slice(1)) : null;
}
