import React, { useState, useRef, useEffect } from "react";
import cytoscape from "cytoscape";
import { motion, AnimatePresence } from "framer-motion";
import {
  Minus,
  Plus,
  Scan,
  Download,
  Layers,
  X,
  ArrowRight,
  Activity,
} from "lucide-react";
import { money } from "./data";

function graphData(c, dataset, expanded, show, branch) {
  if (dataset) {
    const sel = dataset.rows.slice(0, 45);
    const stats = new Map();
    const ensure = (id) => {
      if (!stats.has(id)) {
        stats.set(id, {
          inflowCount: 0,
          outflowCount: 0,
          receivedTotal: 0,
          sentTotal: 0,
        });
      }
      return stats.get(id);
    };

    sel.forEach((r) => {
      const amt = Number(r.amount) || 0;
      const s = ensure(r.sender_id);
      s.outflowCount += 1;
      s.sentTotal += amt;
      const rec = ensure(r.receiver_id);
      rec.inflowCount += 1;
      rec.receivedTotal += amt;
    });

    const nodes = Array.from(stats.entries()).map(([id, st]) => {
      const isHub = st.inflowCount >= 2 && st.outflowCount >= 1;
      return {
        data: {
          id,
          label: id,
          kind: isHub ? "hub" : "account",
          ...st,
        },
      };
    });

    const edges = sel.map((r, i) => ({
      data: {
        id: "@" + i,
        source: r.sender_id,
        target: r.receiver_id,
        label: money(r.amount),
        info: r.transaction_id,
        amount: Number(r.amount) || 0,
        timestamp: r.timestamp || "",
        channel: r.channel || "",
        device_id: r.device_id || "",
        remarks: r.remarks || "",
      },
    }));

    return [...nodes, ...edges];
  }

  const data = [];
  const add = (id, label, kind, n, extra = {}) =>
    data.push({ data: { id, label, n, kind, ...extra } });
  const edge = (source, target, label, kind, info, extra = {}) =>
    data.push({ data: { source, target, label, kind, info, ...extra } });

  add(c.nodes[0].id, c.nodes[0].id, "source", 0, {
    sentTotal: c.nodes[0].amount,
  });
  add(c.nodes[7].id, c.nodes[7].id, "dest", 7, {
    receivedTotal: c.nodes[7].amount,
  });
  for (let i = 0; i < 3; i++) {
    if (branch >= 0 && branch !== i) continue;
    if (!expanded.includes(i)) {
      const id = "branch" + i;
      add(id, "2 accounts", "cluster", i);
      edge(c.nodes[0].id, id, money(c.nodes[i + 1].amount));
      edge(id, c.nodes[7].id, "");
    } else {
      for (const n of [1 + i, 4 + i])
        add(c.nodes[n].id, c.nodes[n].id, "account", n, {
          receivedTotal: c.nodes[n].amount,
        });
      for (const t of [c.txns[i], c.txns[i + 3], c.txns[i + 6]])
        if (t)
          edge(t.from.id, t.to.id, money(t.amount), "flow", t.id, {
            amount: t.amount,
            timestamp: t.time || "",
            channel: t.channel || "",
          });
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
    [layout, V] = useState(dataset ? "Spread" : "Flow"),
    [info, I] = useState(null);
  const box = useRef(),
    graph = useRef();

  const adjust = () => {
    const g = graph.current;
    if (!g) return;
    g.stop(true, false);
    g.resize();
    g.animate(
      { fit: { padding: 48 } },
      { duration: 320, easing: "ease-out-cubic" },
    );
  };

  useEffect(() => {
    if (dataset && layout === "Flow") {
      V("Spread");
    }
  }, [dataset]);

  useEffect(() => {
    I(null);
    const night = document.documentElement.dataset.theme === "night",
      text = night ? "#fff4de" : "#283733",
      paper = night ? "#301727" : "#fffcf5";

    const cy = cytoscape({
      container: box.current,
      elements: graphData(c, dataset, expanded, links, branch),
      minZoom: 0.2,
      maxZoom: 4,
      layout: { name: "preset" },
      style: [
        {
          selector: "node",
          style: {
            "background-color": "#008f84",
            width: 38,
            height: 38,
            "border-width": 3,
            "border-color": paper,
            "outline-width": 2,
            "outline-color": "#009487",
            label: "data(label)",
            "text-margin-y": 9,
            "text-valign": "bottom",
            color: text,
            "font-size": 12,
            "font-weight": 600,
            "font-family": "Manrope Variable, sans-serif",
            "text-background-opacity": 0.85,
            "text-background-color": paper,
            "text-background-padding": 3,
            "text-background-shape": "roundrectangle",
            "transition-property":
              "opacity, width, height, background-color, outline-width, outline-color",
            "transition-duration": "220ms",
          },
        },
        {
          selector: 'node[kind="hub"]',
          style: {
            "background-color": "#d97706",
            "outline-color": "#f59e0b",
            width: 46,
            height: 46,
          },
        },
        {
          selector: 'node[kind="source"]',
          style: { "background-color": "#545750", width: 52, height: 52 },
        },
        {
          selector: 'node[kind="dest"]',
          style: {
            "background-color": "#96274b",
            width: 52,
            height: 52,
            "outline-color": "#9b395f",
          },
        },
        {
          selector: 'node[kind="cluster"]',
          style: {
            shape: "hexagon",
            "background-color": "#009786",
            label: "+",
            "font-size": 24,
            "text-valign": "center",
            "text-margin-y": 0,
            "text-background-opacity": 0,
            color: "#fff",
          },
        },
        {
          selector: 'node[kind="beneficiary"],node[kind="device"]',
          style: {
            shape: "round-rectangle",
            "background-color": "#a25d47",
            "outline-color": "#b3815e",
            width: 34,
            height: 30,
          },
        },
        {
          selector: "edge",
          style: {
            "curve-style": "bezier",
            width: 2.2,
            "line-color": "#189b92",
            "target-arrow-color": "#189b92",
            "target-arrow-shape": "triangle",
            "arrow-scale": 1.1,
            label: "data(label)",
            "font-size": 11,
            "font-weight": 600,
            color: text,
            "text-background-opacity": 0.92,
            "text-background-color": paper,
            "text-background-padding": 3,
            "text-background-shape": "roundrectangle",
            "transition-property": "opacity, width, line-color",
            "transition-duration": "220ms",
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
        { selector: ".mute", style: { opacity: 0.14 } },
        {
          selector: ":selected",
          style: {
            "outline-width": 5,
            "outline-color": "#2dd4bf",
            width: 48,
            height: 48,
          },
        },
        {
          selector: "edge:selected",
          style: {
            width: 4,
            "line-color": "#2dd4bf",
            "target-arrow-color": "#2dd4bf",
          },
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
      adjust();
    } else {
      const layoutConfig =
        layout === "Orbit"
          ? {
            name: "circle",
            spacingFactor: 1.5,
            padding: 44,
            avoidOverlap: true,
            animate: true,
            animationDuration: 600,
            animationEasing: "ease-out-cubic",
          }
          : layout === "Spread"
            ? {
              name: "cose",
              nodeRepulsion: 22000,
              idealEdgeLength: 170,
              edgeElasticity: 90,
              gravity: 0.25,
              numIter: 800,
              nodeDimensionsIncludeLabels: true,
              padding: 44,
              animate: true,
              animationDuration: 650,
              animationEasing: "ease-out-cubic",
            }
            : {
              name: "breadthfirst",
              spacingFactor: 1.9,
              directed: true,
              avoidOverlap: true,
              nodeDimensionsIncludeLabels: true,
              padding: 44,
              animate: true,
              animationDuration: 600,
              animationEasing: "ease-out-cubic",
            };
      cy.layout(layoutConfig).run();
    }

    const selectElement = (el) => {
      const d = el.data();
      if (d.kind === "cluster") {
        E((a) => [...a, d.n]);
        return;
      }
      cy.elements().removeClass("mute");
      if (el.isNode()) {
        cy.elements().difference(el.closedNeighborhood()).addClass("mute");
        const neighbors = el
          .neighborhood("node")
          .map((n) => n.id())
          .slice(0, 6);
        I({
          type: "node",
          title: d.label || d.id,
          id: d.id,
          kind: d.kind,
          num: d.n,
          degree: el.degree(),
          inflowCount: d.inflowCount || 0,
          outflowCount: d.outflowCount || 0,
          receivedTotal: d.receivedTotal || 0,
          sentTotal: d.sentTotal || 0,
          neighbors,
        });
      } else {
        cy.elements()
          .difference(el.connectedNodes().union(el))
          .addClass("mute");
        I({
          type: "edge",
          title: d.info || "Transfer",
          id: d.id,
          source: d.source,
          target: d.target,
          amount: d.amount,
          label: d.label,
          channel: d.channel,
          timestamp: d.timestamp,
          remarks: d.remarks,
        });
      }
    };

    cy.on("tap", "node,edge", (e) => selectElement(e.target));
    cy.on("tap", (e) => {
      if (e.target === cy) {
        cy.elements().removeClass("mute");
        I(null);
      }
    });
    cy.on("mouseover", "node,edge", () => (box.current.style.cursor = "pointer"));
    cy.on("mouseout", "node,edge", () => (box.current.style.cursor = "default"));

    let firstResize = true;
    const obs = new ResizeObserver(() => {
      if (firstResize) {
        firstResize = false;
        cy.resize();
        return;
      }
      cy.resize();
    });
    obs.observe(box.current);
    return () => {
      obs.disconnect();
      cy.stop(true, false);
      cy.destroy();
      graph.current = null;
    };
  }, [c, dataset, layout, expanded, branch, links, theme]);

  const zoom = (x) => {
    const g = graph.current;
    if (!g) return;
    const nextLevel = Math.min(g.maxZoom(), Math.max(g.minZoom(), g.zoom() * x));
    g.stop(true, false);
    g.animate(
      {
        zoom: {
          level: nextLevel,
          renderedPosition: { x: g.width() / 2, y: g.height() / 2 },
        },
      },
      { duration: 220, easing: "ease-out-cubic" },
    );
  };

  const focusNode = (nodeId) => {
    const g = graph.current;
    if (!g) return;
    const node = g.getElementById(nodeId);
    if (!node || node.empty()) return;
    g.elements().unselect();
    node.select();
    node.emit("tap");
    g.stop(true, false);
    g.animate(
      {
        center: { eles: node },
      },
      { duration: 320, easing: "ease-out-cubic" },
    );
  };

  return (
    <div className="paper cyber" style={{ position: "relative" }}>
      <div className="flowtoolbar">
        <select
          aria-label="Network layout"
          value={layout}
          onChange={(e) => V(e.target.value)}
        >
          <option>Spread</option>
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

      <div style={{ position: "relative" }}>
        <div
          className="canvas3"
          ref={box}
          data-lenis-prevent
          role="img"
          aria-label="Interactive transfer graph. Click any node or edge for details."
        />

        <AnimatePresence>
          {info && (
            <motion.div
              key={info.id}
              initial={{ opacity: 0, y: 12, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 8, scale: 0.97 }}
              transition={{ duration: 0.2, ease: "easeOut" }}
              style={{
                position: "absolute",
                top: 14,
                right: 14,
                width: 280,
                maxWidth: "calc(100% - 28px)",
                background: "var(--card, #1f101a)",
                border: "1px solid rgba(45, 212, 191, 0.35)",
                borderRadius: 12,
                padding: "12px 14px",
                boxShadow: "0 12px 30px rgba(0,0,0,0.35)",
                zIndex: 10,
                fontSize: 13,
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 8,
                }}
              >
                <span
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 6,
                    fontWeight: 700,
                    color: "#2dd4bf",
                  }}
                >
                  <Activity size={15} />
                  {info.type === "node" ? "Account Details" : "Transfer Details"}
                </span>
                <button
                  aria-label="Close details"
                  onClick={() => {
                    graph.current?.elements().removeClass("mute").unselect();
                    I(null);
                  }}
                  style={{
                    background: "transparent",
                    border: "none",
                    cursor: "pointer",
                    color: "inherit",
                    padding: 2,
                  }}
                >
                  <X size={15} />
                </button>
              </div>

              <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 6 }}>
                {info.title}
              </div>

              {info.type === "node" ? (
                <>
                  <div style={{ opacity: 0.85, marginBottom: 8 }}>
                    {info.kind === "hub"
                      ? "Potential pass-through hub (multiple inflows + outflows)"
                      : `${info.degree} connected transfer(s)`}
                  </div>
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "1fr 1fr",
                      gap: 6,
                      marginBottom: 10,
                    }}
                  >
                    <div>
                      <div style={{ fontSize: 11, opacity: 0.65 }}>Received</div>
                      <div style={{ fontWeight: 600 }}>
                        {money(info.receivedTotal)} ({info.inflowCount})
                      </div>
                    </div>
                    <div>
                      <div style={{ fontSize: 11, opacity: 0.65 }}>Sent</div>
                      <div style={{ fontWeight: 600 }}>
                        {money(info.sentTotal)} ({info.outflowCount})
                      </div>
                    </div>
                  </div>
                  {info.neighbors.length > 0 && (
                    <div>
                      <div style={{ fontSize: 11, opacity: 0.65, marginBottom: 4 }}>
                        Connected Accounts (click to focus)
                      </div>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                        {info.neighbors.map((nid) => (
                          <button
                            key={nid}
                            onClick={() => focusNode(nid)}
                            style={{
                              fontSize: 11,
                              padding: "3px 7px",
                              borderRadius: 6,
                              border: "1px solid rgba(45,212,191,0.35)",
                              background: "rgba(45,212,191,0.1)",
                              color: "inherit",
                              cursor: "pointer",
                            }}
                          >
                            {nid}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <div style={{ display: "grid", gap: 5 }}>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 6,
                      fontWeight: 600,
                    }}
                  >
                    <span>{info.source}</span>
                    <ArrowRight size={14} />
                    <span>{info.target}</span>
                  </div>
                  <div>
                    Amount: <strong>{info.label}</strong>
                    {info.channel ? ` · ${info.channel}` : ""}
                  </div>
                  {info.timestamp && (
                    <div style={{ fontSize: 11, opacity: 0.75 }}>
                      Time: {info.timestamp}
                    </div>
                  )}
                  {info.remarks && (
                    <div style={{ fontSize: 11, opacity: 0.85 }}>
                      Note: {info.remarks}
                    </div>
                  )}
                </div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <div className="between canvasFoot">
        <span>
          {info
            ? info.type === "node"
              ? `${info.title} · ${info.degree} link(s) · Click background to reset`
              : `${info.title} · ${info.source} → ${info.target}`
            : dataset && dataset.rows.length > 45
              ? `Showing 45 of ${dataset.rows.length} loaded transfers in graph`
              : "Click any account or arrow for full context. Drag nodes to rearrange."}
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
