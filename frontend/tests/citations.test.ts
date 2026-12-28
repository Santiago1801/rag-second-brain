import assert from "node:assert/strict";
import { test } from "node:test";

import { citesAnySource, getCitationIndex, remarkCitations } from "../src/chat/utils/citations.ts";

function citedIndexes(text: string): (number | null)[] {
  const paragraph = { type: "paragraph", children: [{ type: "text", value: text }] };
  remarkCitations()({ type: "root", children: [paragraph] });
  return (paragraph.children as { type: string; url?: string }[])
    .filter((node) => node.type === "link")
    .map((node) => getCitationIndex(node.url));
}

test("recognizes citations with normal brackets", () => {
  assert.deepEqual(citedIndexes("Costs 6000 [3]. More [1][2]."), [2, 0, 1]);
});

test("recognizes the brackets that gpt-oss writes", () => {
  assert.deepEqual(citedIndexes("Costs 6000【3】 and【1†L2-L4】."), [2, 0]);
});

test("an answer cites a source only if that source exists", () => {
  assert.equal(citesAnySource("Costs 6000 [3].", 12), true);
  assert.equal(citesAnySource("Costs 6000【3】.", 12), true);
  assert.equal(citesAnySource("Costs 6000 [13].", 12), false);
  assert.equal(citesAnySource("Costs 6000.", 12), false);
  assert.equal(citesAnySource("See [0].", 12), false);
});
