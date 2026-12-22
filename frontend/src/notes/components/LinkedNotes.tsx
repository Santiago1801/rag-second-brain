import type { WikilinkNavigation } from "./MarkdownPreview";

interface LinkedNotesProps {
  targets: ReadonlyArray<string>;
  wikilinks: WikilinkNavigation;
}

export function LinkedNotes({ targets, wikilinks }: LinkedNotesProps) {
  if (targets.length === 0) {
    return null;
  }
  return (
    <div className="linked-notes">
      <span className="field-label">Linked notes</span>
      {targets.map((target) => {
        const blockedReason = wikilinks.getBlockedReason(target);
        return (
          <button
            key={target}
            type="button"
            className="link-btn"
            disabled={blockedReason !== null}
            title={blockedReason ?? `Open "${target}"`}
            onClick={() => wikilinks.onOpen(target)}
          >
            {target}
          </button>
        );
      })}
    </div>
  );
}
