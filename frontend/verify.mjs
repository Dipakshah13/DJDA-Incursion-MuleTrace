import { cases, report } from "./data.js";
import { createPDF, graphSvg } from "./exports.js";
import { sample, normalize, LocalSource } from "./adapter.ts";
import fs from "node:fs";
import assert from "node:assert/strict";
const list = await new LocalSource(new File([sample], "demo.csv")).load();
assert.equal(list.rows.length, 4);
assert.throws(
  () => normalize("duplicate", list.rows.concat(list.rows)),
  /Duplicate/,
);
assert.throws(
  () => normalize("invalid", [{ ...list.rows[0], amount: -4 }]),
  /amount/,
);
assert.deepEqual(
  (
    await new LocalSource(
      new File([JSON.stringify(list.rows.slice().reverse())], "test.json"),
    ).load()
  ).rows,
  list.rows,
);
await assert.rejects(
  new LocalSource(new File(["{"], "broken.json")).load(),
  /Invalid JSON/,
);
await assert.rejects(
  new LocalSource(new File([sample + ",extra"], "broken.csv")).load(),
  /CSV format/,
);
assert.throws(
  () => normalize("oversize", Array(1001).fill(list.rows[0])),
  /1,000/,
);
assert.throws(
  () => normalize("invalid", [{ ...list.rows[0], timestamp: "missing" }]),
  /timestamp/,
);
console.log("CSV and JSON parsing, sorting, validation and row limit verified");
for (const c of cases) {
  const pdf = await createPDF(c);
  const b = Buffer.from(pdf.output("arraybuffer")),
    s = graphSvg(c);
  assert.equal(pdf.getNumberOfPages(), 1);
  for (const n of c.nodes) assert(s.includes(n.id));
  for (const t of c.txns) assert(b.includes(t.id));
  assert.deepEqual(
    report(c).flatMap((r) => r.records),
    c.txns,
  );
  for (const stage of report(c))
    assert.equal(
      stage.records.reduce((x, r) => x + r.amount, 0),
      c.amount,
    );
  if (process.env.EXPORT_TMP) fs.writeFileSync("/tmp/" + c.id + ".pdf", b);
  console.log(c.id, "PDF, graph, citations and amounts verified");
}
import { record, matches, initialFilters } from "./investigation.js";
const match = (text, filters = {}) =>
  cases
    .filter((c) => matches(c, text, { ...initialFilters, ...filters }))
    .map((c) => c.id);
assert.deepEqual(match("dv-7402 4821"), ["MT-0248"]);
assert.deepEqual(match("", { minimum: "60000", risk: "91" }), []);
assert.deepEqual(match("120,000", { date: "27 Dec 2026" }), ["MT-0247"]);
assert.deepEqual(match("", { device: true }), ["MT-0248"]);
assert.deepEqual(match("", { maximum: "40000" }), ["MT-0246"]);
let stack = { past: [], future: [] };
const changes = [
  { key: "mtFlags" },
  { key: "mtReviews" },
  { key: "mtNotes:demo" },
];
for (const a of changes) stack = record(stack, a);
for (const a of [...changes].reverse()) {
  assert.equal(stack.past.at(-1), a);
  stack = record(stack, { type: "undo" });
}
for (const a of changes) {
  assert.equal(stack.future[0], a);
  stack = record(stack, { type: "redo" });
}
stack = record(record(stack, { type: "undo" }), { key: "mtFlags" });
assert.equal(stack.future.length, 0);
for (let i = 0; i < 65; i++) stack = record(stack, { i });
assert.equal(stack.past.length, 50);
console.log(
  "Verified search, overlapping filters, undo, redo, branching and history limit",
);
