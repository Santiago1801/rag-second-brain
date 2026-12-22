import type { ChatMessage } from "../../shared/types/rag";
import { createInlineTokenPlugin } from "../../shared/utils/remarkInlineTokens";

const CITATION_URL_PREFIX = "#citation-";
const CITATION_PATTERN = /\[(\d{1,2})\]/g;

/** Remark plugin: the `[1]` markers written by the model become links to a source. */
export const remarkCitations = createInlineTokenPlugin(CITATION_PATTERN, (match) => ({
  url: `${CITATION_URL_PREFIX}${match[1]}`,
  label: match[1] ?? "",
}));

/** Returns the zero-based source index of a citation link, or null for any other link. */
export function getCitationIndex(url: string | undefined): number | null {
  return url?.startsWith(CITATION_URL_PREFIX)
    ? Number(url.slice(CITATION_URL_PREFIX.length)) - 1
    : null;
}

export function findLastCitedMessage(messages: ReadonlyArray<ChatMessage>): ChatMessage | null {
  return messages.reduce<ChatMessage | null>(
    (latest, message) => (message.citations.length > 0 ? message : latest),
    null,
  );
}
