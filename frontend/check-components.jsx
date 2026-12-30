import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { cases } from "./data.js";
import Graph from "./Graph";
import assert from "node:assert/strict";
for (const c of cases)
  for (const vertical of [true, false])
    for (let i = 0; i < 10; i++) {
      const svg = renderToStaticMarkup(
        <Graph
          c={c}
          vertical={vertical}
          camera={i}
          upto={i}
          stage={Math.ceil(i / 3)}
          story
          labels
        />,
      );
      assert(svg.includes(c.nodes[0].id));
      assert(!svg.includes("NaN"));
      assert.equal((svg.match(/<animateMotion/g) || []).length, i ? 1 : 0);
    }
console.log(
  "Verified 60 replay states across all cases and both screen orientations",
);
