import assert from "node:assert/strict";
import { test } from "node:test";

import { findAnchorTarget, rehypeHeadingAnchors, slugifyHeading } from "../src/notes/utils/headingAnchors.ts";

const heading = (text: string) => ({ type: "element", tagName: "h2", properties: {}, children: [{ type: "text", value: text }] });
const link = (href: string) => ({ type: "element", tagName: "a", properties: { href }, children: [] });

function apply(...children: ReturnType<typeof heading | typeof link>[]) {
  const tree = { type: "root", children };
  rehypeHeadingAnchors()(tree);
  return children.map((node) => node.properties as Record<string, unknown>);
}

test("slugs follow the GitHub rules, keeping accents", () => {
  assert.equal(slugifyHeading("1. Planes y precios"), "1-planes-y-precios");
  assert.equal(slugifyHeading("¿Qué problema resuelve?"), "qué-problema-resuelve");
  assert.equal(slugifyHeading("Costos & ventas"), "costos--ventas");
});

test("a link points to its heading, whether or not it is encoded", () => {
  const [target, encoded, plain] = apply(heading("Solución"), link("#soluci%C3%B3n"), link("#solución"));
  assert.equal(encoded?.href, `#${encodeURIComponent(String(target?.id))}`);
  assert.equal(plain?.href, encoded?.href);
});

test("repeated headings get different ids", () => {
  const [first, second, toSecond] = apply(heading("Notas"), heading("Notas"), link("#notas-1"));
  assert.notEqual(first?.id, second?.id);
  assert.equal(toSecond?.href, `#${String(second?.id)}`);
});

test("other links do not change", () => {
  const hrefs = ["https://example.com/#solución", "#wikilink-Plan", "#no-existe", "#%E0%A4%A"];
  const [, ...links] = apply(heading("Solución"), ...hrefs.map(link));
  assert.deepEqual(links.map((item) => item.href), hrefs);
});

test("only links inside the document have an anchor target", () => {
  assert.equal(findAnchorTarget("#heading-soluci%C3%B3n"), "heading-solución");
  assert.equal(findAnchorTarget("https://example.com"), null);
  assert.equal(findAnchorTarget(undefined), null);
});
