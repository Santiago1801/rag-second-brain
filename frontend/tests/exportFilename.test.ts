import assert from "node:assert/strict";
import { test } from "node:test";

import { toExportFilename } from "../src/notes/utils/exportFilename.ts";

test("keeps a readable title", () => {
  assert.equal(toExportFilename("Plan de negocios", "md"), "Plan de negocios.md");
});

test("removes what file systems do not accept", () => {
  assert.equal(toExportFilename('Costos: 2026/27 "final"?', "md"), "Costos 2026 27 final.md");
  assert.equal(toExportFilename("notas...", "md"), "notas.md");
});

test("uses a default name when nothing is left", () => {
  assert.equal(toExportFilename(" ?? ", "md"), "note.md");
});
