import { type MouseEvent, useMemo } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

import { findAnchorTarget, rehypeHeadingAnchors } from "../utils/headingAnchors";
import { getWikilinkTarget, remarkWikilinks } from "../utils/wikilinks";

export interface WikilinkNavigation {
  /** Explains why a link cannot be opened, or returns null when it can. */
  getBlockedReason: (target: string) => string | null;
  onOpen: (target: string) => void;
}

interface MarkdownPreviewProps {
  content: string;
  wikilinks: WikilinkNavigation;
}

const REMARK_PLUGINS = [remarkGfm, remarkWikilinks];
const REHYPE_PLUGINS = [rehypeHeadingAnchors];

/** Moves to a section of the same preview, without touching the address of the application. */
function scrollToSection(event: MouseEvent<HTMLAnchorElement>, id: string): void {
  event.preventDefault();
  const section = event.currentTarget
    .closest(".md-preview")
    ?.querySelector<HTMLElement>(`#${CSS.escape(id)}`);
  if (section) {
    section.tabIndex = -1; // so the keyboard continues from there
    section.focus({ preventScroll: true });
    section.scrollIntoView({ block: "start" });
  }
}

export function MarkdownPreview({ content, wikilinks }: MarkdownPreviewProps) {
  const components = useMemo<Components>(
    () => ({
      a: ({ href, children }) => {
        const target = getWikilinkTarget(href);
        const sectionId = findAnchorTarget(href);
        if (target === null && sectionId !== null) {
          return (
            <a href={href} onClick={(event) => scrollToSection(event, sectionId)}>
              {children}
            </a>
          );
        }
        if (target === null) {
          return (
            <a href={href} target="_blank" rel="noreferrer">
              {children}
            </a>
          );
        }
        const blockedReason = wikilinks.getBlockedReason(target);
        return (
          <button
            type="button"
            className="wikilink"
            disabled={blockedReason !== null}
            title={blockedReason ?? `Open "${target}"`}
            onClick={() => wikilinks.onOpen(target)}
          >
            {children}
          </button>
        );
      },
    }),
    [wikilinks],
  );

  if (content.trim().length === 0) {
    return (
      <div className="md-preview md-preview-empty">
        <p className="muted">The preview appears here as you write.</p>
      </div>
    );
  }

  return (
    <div className="md-preview">
      <ReactMarkdown
        remarkPlugins={REMARK_PLUGINS}
        rehypePlugins={REHYPE_PLUGINS}
        components={components}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
