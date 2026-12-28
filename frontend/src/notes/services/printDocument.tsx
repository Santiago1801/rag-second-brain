import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

import { rehypeHeadingAnchors } from "../utils/headingAnchors";
import { getWikilinkTarget, remarkWikilinks } from "../utils/wikilinks";

const PRINT_STYLES = `
  @page { margin: 18mm; }
  body { margin: 0; color: #17181b; font: 11pt/1.55 system-ui, "Segoe UI", sans-serif; overflow-wrap: anywhere; }
  h1, h2, h3, h4 { margin: 1.4em 0 0.5em; line-height: 1.25; break-after: avoid; }
  h1:first-child { margin-top: 0; }
  a { color: #1a4fa3; }
  pre, blockquote { margin: 0 0 1em; padding: 10px 14px; border-radius: 6px; background: #f2f3f5; }
  pre { white-space: pre-wrap; }
  code { font: 0.9em ui-monospace, Consolas, monospace; }
  blockquote > :last-child { margin-bottom: 0; }
  table { width: 100%; margin: 0 0 1em; border-collapse: collapse; }
  th, td { padding: 6px 8px; border: 1px solid #c9ccd3; text-align: left; vertical-align: top; }
  tr, img { break-inside: avoid; }
  img { max-width: 100%; }
  * { print-color-adjust: exact; }
`;

const COMPONENTS: Components = {
  // Links to other notes lead nowhere outside the application.
  a: ({ href, children }) =>
    getWikilinkTarget(href) === null ? <a href={href}>{children}</a> : <span>{children}</span>,
};

async function renderHtml(title: string, content: string): Promise<string> {
  const { renderToStaticMarkup } = await import("react-dom/server");
  const markup = renderToStaticMarkup(
    <html>
      <head>
        <meta charSet="utf-8" />
        <title>{title}</title>
        <style>{PRINT_STYLES}</style>
      </head>
      <body>
        <ReactMarkdown
          remarkPlugins={[remarkGfm, remarkWikilinks]}
          rehypePlugins={[rehypeHeadingAnchors]}
          components={COMPONENTS}
        >
          {content}
        </ReactMarkdown>
      </body>
    </html>,
  );
  return `<!DOCTYPE html>${markup}`;
}

/** Opens the print dialog of the browser with only the document, to print it or save it as PDF. */
export async function printDocument(title: string, content: string): Promise<void> {
  const html = await renderHtml(title, content);
  const frame = document.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  frame.style.cssText = "position:fixed;width:0;height:0;border:0;visibility:hidden";

  await new Promise<void>((resolve) => {
    frame.addEventListener("load", () => resolve(), { once: true }); // images included
    frame.srcdoc = html;
    document.body.appendChild(frame);
  });

  const target = frame.contentWindow;
  if (!target) {
    frame.remove();
    throw new Error("Could not prepare the document to print.");
  }
  // Browsers suggest the title of the page as the name of the PDF.
  const pageTitle = document.title;
  target.addEventListener(
    "afterprint",
    () => {
      document.title = pageTitle;
      // Removing it inside the event can cancel the dialog in some browsers.
      window.setTimeout(() => frame.remove(), 0);
    },
    { once: true },
  );
  document.title = title;
  target.focus();
  target.print();
}
