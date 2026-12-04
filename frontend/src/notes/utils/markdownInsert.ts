export type MarkdownAction =
  | "h1"
  | "h2"
  | "h3"
  | "bold"
  | "italic"
  | "bulletList"
  | "checklist"
  | "inlineCode"
  | "codeBlock"
  | "quote"
  | "table"
  | "callout"
  | "wikilink";

export interface MarkdownInsertResult {
  nextValue: string;
  nextSelectionStart: number;
  nextSelectionEnd: number;
}

function wrapInline(
  value: string,
  start: number,
  end: number,
  prefix: string,
  suffix: string,
  placeholder: string,
): MarkdownInsertResult {
  const selected = value.slice(start, end);
  const inner = selected.length > 0 ? selected : placeholder;
  const insertion = `${prefix}${inner}${suffix}`;
  const nextValue = `${value.slice(0, start)}${insertion}${value.slice(end)}`;
  const nextSelectionStart = start + prefix.length;
  const nextSelectionEnd = nextSelectionStart + inner.length;
  return { nextValue, nextSelectionStart, nextSelectionEnd };
}

function insertBlock(
  value: string,
  start: number,
  end: number,
  blockText: string,
  selectOffsetStart: number,
  selectOffsetEnd: number,
): MarkdownInsertResult {
  const before = value.slice(0, start);
  const after = value.slice(end);
  const needsLeadingNewline = before.length > 0 && !before.endsWith("\n");
  const leading = needsLeadingNewline ? "\n\n" : "";
  const needsTrailingNewline = after.length > 0 && !after.startsWith("\n");
  const trailing = needsTrailingNewline ? "\n" : "";

  const nextValue = `${before}${leading}${blockText}${trailing}${after}`;
  const baseOffset = before.length + leading.length;
  return {
    nextValue,
    nextSelectionStart: baseOffset + selectOffsetStart,
    nextSelectionEnd: baseOffset + selectOffsetEnd,
  };
}

function insertLinePrefix(
  value: string,
  start: number,
  end: number,
  prefix: string,
  placeholder: string,
): MarkdownInsertResult {
  const selected = value.slice(start, end);
  if (selected.length > 0) {
    const prefixed = selected
      .split("\n")
      .map((line) => `${prefix}${line}`)
      .join("\n");
    const before = value.slice(0, start);
    const after = value.slice(end);
    const leading = before.length > 0 && !before.endsWith("\n") ? "\n" : "";
    const nextValue = `${before}${leading}${prefixed}${after}`;
    const offset = before.length + leading.length;
    return {
      nextValue,
      nextSelectionStart: offset,
      nextSelectionEnd: offset + prefixed.length,
    };
  }

  const block = `${prefix}${placeholder}`;
  return insertBlock(value, start, end, block, prefix.length, block.length);
}

export function applyMarkdownSnippet(
  value: string,
  selectionStart: number,
  selectionEnd: number,
  action: MarkdownAction,
): MarkdownInsertResult {
  const start = Math.max(0, Math.min(selectionStart, value.length));
  const end = Math.max(start, Math.min(selectionEnd, value.length));
  const selected = value.slice(start, end);

  switch (action) {
    case "h1":
      return insertLinePrefix(value, start, end, "# ", "Heading 1");
    case "h2":
      return insertLinePrefix(value, start, end, "## ", "Heading 2");
    case "h3":
      return insertLinePrefix(value, start, end, "### ", "Heading 3");
    case "bold":
      return wrapInline(value, start, end, "**", "**", "bold text");
    case "italic":
      return wrapInline(value, start, end, "*", "*", "italic text");
    case "inlineCode":
      return wrapInline(value, start, end, "`", "`", "code");
    case "wikilink":
      return wrapInline(value, start, end, "[[", "]]", "Target Note");
    case "bulletList":
      return insertLinePrefix(value, start, end, "- ", "List item");
    case "checklist":
      return insertLinePrefix(value, start, end, "- [ ] ", "Task item");
    case "quote":
      return insertLinePrefix(value, start, end, "> ", "Key takeaway or quote");
    case "codeBlock": {
      const codeBody = selected.length > 0 ? selected : "// code snippet";
      const header = "```text\n";
      const block = `${header}${codeBody}\n\`\`\``;
      return insertBlock(
        value,
        start,
        end,
        block,
        header.length,
        header.length + codeBody.length,
      );
    }
    case "table": {
      const tableSnippet = [
        "| Concept | Summary |",
        "| --- | --- |",
        "| Item 1 | Description |",
      ].join("\n");
      return insertBlock(value, start, end, tableSnippet, 2, 9);
    }
    case "callout": {
      const calloutBody = selected.length > 0 ? selected : "Important insight to remember.";
      const prefix = "> **Note:** ";
      const block = `${prefix}${calloutBody}`;
      return insertBlock(value, start, end, block, prefix.length, block.length);
    }
  }
}
