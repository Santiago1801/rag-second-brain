const FALLBACK_NAME = "note";
const MAX_LENGTH = 120;

/** A file name that Windows, macOS and Linux accept, as close as possible to the title. */
export function toExportFilename(title: string, extension: string): string {
  const name = title
    .replace(/[\\/:*?"<>|\p{Cc}]/gu, " ")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, MAX_LENGTH)
    .replace(/[. ]+$/, "");
  return `${name || FALLBACK_NAME}.${extension}`;
}
