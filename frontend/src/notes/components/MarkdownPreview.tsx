import { useMemo } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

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

export function MarkdownPreview({ content, wikilinks }: MarkdownPreviewProps) {
  const components = useMemo<Components>(
    () => ({
      a: ({ href, children }) => {
        const target = getWikilinkTarget(href);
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
      <ReactMarkdown remarkPlugins={REMARK_PLUGINS} components={components}>
        {content}
      </ReactMarkdown>
    </div>
  );
}
