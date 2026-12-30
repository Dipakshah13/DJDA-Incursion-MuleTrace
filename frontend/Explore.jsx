import React, { useState, useRef, useEffect } from "react";
import cytoscape from "cytoscape";
import {
  Minus,
  Plus,
  Scan,
  Download,
  Layers,
  RotateCcw,
  ChevronRight,
} from "lucide-react";
import { money } from "./data";
import { saveFile } from "./exports";
function graphData(c, dataset, expanded, show, branch) {
  if (dataset) {
    const sel = dataset.rows.slice(0, 100);
    return [
      ...Array.from(
        new Set(sel.flatMap((r) => [r.sender_id, r.receiver_id])),
      ).map((id) => ({ data: { id, label: id } })),
      ...sel.map((r, i) => ({
        data: {
          id: "@" + i,
          source: r.sender_id,
          target: r.receiver_id,
          label: money(r.amount),
          info: r.transaction_id,
        },
      })),
    ];
  }
  const data = [];
  const add = (id, label, kind, n) =>
    data.push({ data: { id, label, n, kind } });
  const edge = (source, target, label, kind, info) =>
    data.push({ data: { source, target, label, kind, info } });
  add(c.nodes[0].id, c.nodes[0].id, "source", 0);
  add(c.nodes[7].id, c.nodes[7].id, "dest", 7);
  for (let i = 0; i < 3; i++) {
    if (branch >= 0 && branch !== i) continue;
    if (!expanded.includes(i)) {
      const id = "branch" + i;
      add(id, "2 accounts", "cluster", i);
      edge(c.nodes[0].id, id, money(c.nodes[i + 1].amount));
      edge(id, c.nodes[7].id, "");
    } else {
      for (const n of [1 + i, 4 + i])
        add(c.nodes[n].id, c.nodes[n].id, "account", n);
      for (const t of [c.txns[i], c.txns[i + 3], c.txns[i + 6]])
        if (t) edge(t.from.id, t.to.id, money(t.amount), "flow", t.id);
    }
  }
  if (show && expanded.length) {
    for (const [id, kind, list] of [
      [c.device, "device", c.shared],
      [c.beneficiary, "beneficiary", [4, 5, 6]],
    ]) {
      let nums = list.filter(
        (n) =>
          expanded.includes((n - 1) % 3) &&
          (branch < 0 || (n - 1) % 3 === branch),
      );
      if (nums.length) {
        add(id, id, kind);
        nums.forEach((n) => edge(c.nodes[n].id, id, "", "shared"));
      }
    }
  }
  return data;
}
export default function Explore({ c, dataset, open, theme }) {
  const [expanded, E] = useState([0, 1, 2]),
    [links, L] = useState(true),
    [branch, S] = useState(-1),
    [layout, V] = useState("Flow"),
    [info, I] = useState(null);
  const box = useRef(),
    graph = useRef(),
    details = useRef();
  const adjust = () => {
    graph.current?.resize();
    graph.current?.fit(undefined, 28);
  };
  useEffect(() => {
    I(null);
    const night = document.documentElement.dataset.theme === "night",
      text = night ? "#fff4de" : "#283733",
      paper = night ? "#301727" : "#fffcf5";
    const cy = cytoscape({
      container: box.current,
      elements: graphData(c, dataset, expanded, links, branch),
      minZoom: 0.15,
      maxZoom: 5,
      layout: { name: "preset" },
      style: [
        {
          selector: "node",
          style: {
            "background-color": "#008f84",
            width: 40,
            height: 40,
            "border-width": 4,
            "border-color": paper,
            "outline-width": 1,
            "outline-color": "#009487",
            label: "data(label)",
            "text-margin-y": 7,
            "text-valign": "bottom",
            color: text,
            "font-size": 15,
            "font-weight": 600,
            "font-family": "Manrope Variable, sans-serif",
            "text-outline-color": paper,
            "text-outline-width": 3,
          },
        },
        {
          selector: 'node[kind="source"]',
          style: { "background-color": "#545750", width: 54, height: 54 },
        },
        {
          selector: 'node[kind="dest"]',
          style: {
            "background-color": "#96274b",
            width: 54,
            height: 54,
            "outline-color": "#9b395f",
          },
        },
        {
          selector: 'node[kind="cluster"]',
          style: {
            shape: "hexagon",
            "background-color": "#009786",
            label: "+",
            "font-size": 26,
            "text-valign": "center",
            "text-margin-y": 0,
            "text-outline-width": 0,
            color: "#fff",
          },
        },
        {
          selector: 'node[kind="beneficiary"],node[kind="device"]',
          style: {
            shape: "round-rectangle",
            "background-color": "#a25d47",
            "outline-color": "#b3815e",
            width: 36,
            height: 31,
          },
        },
        {
          selector: "edge",
          style: {
            "curve-style": "bezier",
            width: 2,
            "line-color": "#189b92",
            "target-arrow-color": "#189b92",
            "target-arrow-shape": "triangle",
            label: "data(label)",
            "font-size": 14,
            color: text,
            "text-background-opacity": 1,
            "text-background-color": paper,
            "text-background-padding": 4,
            "text-background-shape": "roundrectangle",
          },
        },
        {
          selector: 'edge[kind="shared"]',
          style: {
            "line-style": "dashed",
            "line-color": "#aa775b",
            "target-arrow-shape": "none",
          },
        },
        { selector: ".mute", style: { opacity: 0.12 } },
        {
          selector: ":selected",
          style: { "outline-width": 5, "outline-color": "#2dd4bf" },
        },
      ],
    });
    graph.current = cy;
    if (layout === "Flow" && !dataset) {
      const mobile = box.current.clientWidth < 650;
      cy.nodes().forEach((n) => {
        const k = n.data("n"),
          kind = n.data("kind");
        let [x, y] =
          kind === "device"
            ? [98, -181]
            : kind === "beneficiary"
              ? [622, 181]
              : kind === "cluster"
                ? [360, (k - 1) * 137]
                : k === 0
                  ? [0, 0]
                  : k === 7
                    ? [720, 0]
                    : [k < 4 ? 235 : 485, (((k - 1) % 3) - 1) * 137];
        n.position(mobile ? { x: y, y: x } : { x, y });
      });
    } else
      cy.layout({
        name:
          layout === "Orbit"
            ? "circle"
            : dataset && dataset.accounts.length > 35
              ? "grid"
              : "breadthfirst",
        spacingFactor: 1.25,
        directed: true,
        avoidOverlap: true,
      }).run();
    adjust();
    const obs = new ResizeObserver(adjust);
    obs.observe(box.current);
    cy.on("tap", "node,edge", (e) => {
      const el = e.target,
        d = el.data();
      if (d.kind === "cluster") {
        E((a) => [...a, d.n]);
        return;
      }
      cy.elements().removeClass("mute");
      if (el.isNode())
        cy.elements().difference(el.closedNeighborhood()).addClass("mute");
      I({
        title: d.info || d.label || "Shared connection",
        id: d.id,
        sub: el.isEdge()
          ? d.source + " to " + d.target
          : el.degree() + " links",
        kind: d.kind,
        num: d.n,
      });
    });
    cy.on("tap", (e) => {
      if (e.target === cy) {
        cy.elements().removeClass("mute");
        I(null);
      }
    });
    cy.on("mouseover", "node", () => (box.current.style.cursor = "grab"));
    cy.on("mouseout", "node", () => (box.current.style.cursor = "default"));
    return () => {
      obs.disconnect();
      cy.destroy();
      graph.current = null;
    };
  }, [c, dataset, layout, expanded, branch, links, theme]);
  const zoom = (x) => {
    let g = graph.current;
    g.zoom({
      level: g.zoom() * x,
      renderedPosition: { x: g.width() / 2, y: g.height() / 2 },
    });
  };
  return (
    <div className="paper cyber">
      <div className="flowtoolbar">
        <select
          aria-label="Network layout"
          value={layout}
          onChange={(e) => V(e.target.value)}
        >
          <option>Flow</option>
          <option>Orbit</option>
        </select>
        {!dataset && (
          <>
            <select
              aria-label="Isolate branch"
              value={branch}
              onChange={(e) => S(+e.target.value)}
            >
              <option value={-1}>All branches</option>
              {c.nodes.slice(1, 4).map((x, i) => (
                <option key={x.id} value={i}>
                  {x.id}
                </option>
              ))}
            </select>
            <button
              className="outline"
              onClick={() => E(expanded.length ? [] : [0, 1, 2])}
            >
              {expanded.length ? "Fold branches" : "Expand all"}
            </button>
            <button
              aria-pressed={links}
              className="outline"
              onClick={() => L(!links)}
            >
              <Layers />
              {links ? "Hide shared links" : "Show shared links"}
            </button>
          </>
        )}
        <button
          className="outline"
          onClick={() => {
            const a = document.createElement("a");
            a.href = graph.current.png({
              full: true,
              bg: getComputedStyle(box.current)
                .getPropertyValue("--card")
                .trim(),
              maxWidth: 2500,
              maxHeight: 2500,
            });
            a.download = (c?.id || "preview") + "-network.png";
            a.click();
          }}
        >
          <Download />
          PNG
        </button>
      </div>
      <div
        className="canvas3"
        ref={box}
        data-lenis-prevent
        role="img"
        aria-label="Interactive transfer graph. Use the branch list below for keyboard navigation."
      />
      <div className="between canvasFoot">
        <span>
          {info
            ? info.title + " · " + info.sub
            : dataset && dataset.rows.length > 100
              ? "Showing the first 100 transfers"
              : "Drag nodes to rearrange. Select a node to isolate its links."}
        </span>
        {info && c && Number.isInteger(info.num) && (
          <button className="link" onClick={() => open(c.nodes[info.num])}>
            Account profile
          </button>
        )}
        {info?.title?.startsWith("TXN-") && c && (
          <button
            className="link"
            onClick={() => open(c.txns.find((t) => t.id === info.title))}
          >
            Open transfer
          </button>
        )}
        <div className="zoomtools">
          <button aria-label="Zoom out" onClick={() => zoom(0.8)}>
            <Minus />
          </button>
          <button aria-label="Zoom in" onClick={() => zoom(1.25)}>
            <Plus />
          </button>
          <button title="Fit graph" onClick={adjust}>
            <Scan />
          </button>
        </div>
      </div>
      {!dataset && (
        <div className="branches">
          {[0, 1, 2].map((i) => (
            <button
              key={i}
              aria-expanded={expanded.includes(i)}
              onClick={() => {
                S(-1);
                E((a) =>
                  a.includes(i) ? a.filter((j) => j !== i) : [...a, i],
                );
              }}
            >
              {expanded.includes(i) ? <Minus /> : <Plus />}
              {c.nodes[1 + i].id} · {money(c.nodes[1 + i].amount)}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
