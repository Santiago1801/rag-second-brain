import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface MarkdownPreviewProps {
  content: string;
}

export function MarkdownPreview({ content }: MarkdownPreviewProps) {
  if (content.trim().length === 0) {
    return (
      <div className="md-preview md-preview-empty">
        <p className="muted">
          Live Markdown preview will appear here. Use the guided toolbar above to insert headings,
          checklists, code blocks, tables, or <code>[[wikilinks]]</code>.
        </p>
      </div>
    );
  }

  return (
    <div className="md-preview">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
    </div>
  );
}
