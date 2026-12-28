import type { ChatMessage } from "../../shared/types/rag";
import { createInlineTokenPlugin } from "../../shared/utils/remarkInlineTokens.ts";

const CITATION_URL_PREFIX = "#citation-";
/** Some models, such as gpt-oss, write `【1】` or `【1†L2-L4】` whatever the prompt asks for. */
const CITATION_PATTERN = /\[(\d{1,2})\]|【(\d{1,2})(?:†[^】]*)?】/g;

/** Remark plugin: the `[1]` markers written by the model become links to a source. */
export const remarkCitations = createInlineTokenPlugin(CITATION_PATTERN, (match) => {
  const number = match[1] ?? match[2] ?? "";
  return { url: `${CITATION_URL_PREFIX}${number}`, label: number };
});

/** Returns the zero-based source index of a citation link, or null for any other link. */
export function getCitationIndex(url: string | undefined): number | null {
  return url?.startsWith(CITATION_URL_PREFIX)
    ? Number(url.slice(CITATION_URL_PREFIX.length)) - 1
    : null;
}

/** False when nothing in the answer points to one of the sources it received. */
export function citesAnySource(content: string, sourceCount: number): boolean {
  return [...content.matchAll(CITATION_PATTERN)].some((match) => {
    const number = Number(match[1] ?? match[2]);
    return number >= 1 && number <= sourceCount;
  });
}

export function findLastCitedMessage(messages: ReadonlyArray<ChatMessage>): ChatMessage | null {
  return messages.reduce<ChatMessage | null>(
    (latest, message) => (message.citations.length > 0 ? message : latest),
    null,
  );
}
