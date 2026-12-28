import type { Note } from "../../shared/types/note";
import { createInlineTokenPlugin } from "../../shared/utils/remarkInlineTokens";

const WIKILINK_URL_PREFIX = "#wikilink-";
const WIKILINK_PATTERN = /\[\[([^[\]\n]+)\]\]/g;

/** Same normalization the backend uses to resolve links: no accents, extra spaces or case. */
function toLookupKey(value: string): string {
  return value
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();
}

export function findNoteByWikilink(notes: ReadonlyArray<Note>, target: string): Note | null {
  const key = toLookupKey(target).replace(/\.md$/, "").trim();
  if (key.length === 0) {
    return null;
  }
  return (
    notes.find((note) => toLookupKey(note.title) === key) ??
    notes.find((note) => note.slug.toLowerCase() === key) ??
    null
  );
}

export function getWikilinkTarget(url: string | undefined): string | null {
  return url?.startsWith(WIKILINK_URL_PREFIX)
    ? decodeURIComponent(url.slice(WIKILINK_URL_PREFIX.length))
    : null;
}

/** Remark plugin: `[[Target]]` and `[[Target|Alias]]` become internal links. */
export const remarkWikilinks = createInlineTokenPlugin(WIKILINK_PATTERN, (match) => {
  const [rawTarget = "", alias] = (match[1] ?? "").split("|", 2);
  const target = rawTarget.trim();
  if (target.length === 0) {
    return null;
  }
  return {
    url: `${WIKILINK_URL_PREFIX}${encodeURIComponent(target)}`,
    label: alias?.trim() || target,
  };
});
