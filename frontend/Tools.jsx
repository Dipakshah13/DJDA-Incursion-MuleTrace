import { Presentation, LayoutDashboard } from "lucide-react";
import { SignalArt } from "./Actions";
import { useMotionPreference } from "./motionPreference";
import { Comparison, Review, ExplainFactors, ReportButtons } from "./Controls";
import { Upload, Settings, LayoutGrid, LogIn, Layers } from "lucide-react";
import React, { useState, useRef, useEffect } from "react";
import { fetchAlertDetails, fetchCaseSummary, fetchModelMetrics, fetchWatchlist } from "./api";
import { motion, animate, AnimatePresence } from "framer-motion";
import {
  Fingerprint,
  ShieldCheck,
  Sparkles,
  ChartColumn,
  History,
  ChevronRight,
  Download,
  MonitorSmartphone,
  Check,
  Flag,
  X,
  Clock,
  Network,
  FileCheck2,
  Search,
  Play,
  Moon,
  Files,
  FolderOpen,
} from "lucide-react";
import { money, cases, report } from "./data";
const ease = [0.17, 0.91, 0.24, 1];
export function Count({ value, currency = false }) {
  const el = useRef(),
    reduced = useMotionPreference();
  useEffect(() => {
    if (reduced) {
      if (el.current) el.current.textContent = currency ? money(value) : value;
      return;
    }
    const a = animate(0, value, {
      duration: 1.15,
      ease,
      onUpdate: (v) => {
        if (el.current)
          el.current.textContent = currency
            ? money(Math.round(v))
            : Math.round(v);
      },
    });
    return () => a.stop();
  }, [value, reduced]);
  return <span ref={el}>{currency ? money(value) : value}</span>;
}
export function Intro({ finish }) {
  useEffect(() => {
    const t = setTimeout(finish, 2350);
    return () => clearTimeout(t);
  }, []);
  return (
    <motion.div
      className="splash"
      exit={{ opacity: 0, clipPath: "inset(0 0 100% 0)" }}
      transition={{ duration: 0.4, ease }}
    >
      <div className="orbits4" aria-hidden>
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <i key={i} style={{ "--i": i }} />
        ))}
      </div>
      <svg viewBox="0 0 1000 160" width="100%" fill="none">
        {Array.from({ length: 19 }, (_, i) => (
          <motion.path
            key={"r" + i}
            stroke={i % 2 ? "#009688" : "#9d4568"}
            strokeWidth="1.3"
            fill="none"
            initial={{ pathLength: 0, opacity: 0 }}
            animate={{ pathLength: 1, opacity: [0, 0.72, 0] }}
            transition={{ duration: 1.2, delay: i * 0.023 }}
            d={
              "M1100 " +
              (80 + (i - 9) * 22) +
              " C 770 80 652 " +
              (80 + (9 - i) * 32) +
              " 502 80"
            }
          />
        ))}
        {[-1, 0, 1].map((i) => (
          <motion.path
            key={i}
            stroke="#009f91"
            strokeWidth="2"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: [0, 1, 1], pathOffset: [0, 0, 1] }}
            transition={{ duration: 1.15, times: [0, 0.61, 1] }}
            d={
              "M-10 80H145 C 305 80 240 " +
              (80 + i * 62) +
              " 336 " +
              (80 + i * 62) +
              " S 445 80 500 80"
            }
          />
        ))}
        {["M464 104V56L500 94L536 56V104", "M464 104L500 66L536 104"].map(
          (p, i) => (
            <motion.path
              stroke={i ? "#009f91" : "#222c29"}
              strokeWidth="12"
              strokeLinecap="round"
              strokeLinejoin="round"
              key={p}
              d={p}
              initial={{ pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: 1 }}
              transition={{ duration: 0.65, delay: 0.58 + i * 0.13, ease }}
            />
          ),
        )}
      </svg>
      <motion.b
        initial={{ y: 16, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ delay: 0.95, duration: 0.55, ease }}
      >
        MuleTrace
      </motion.b>
      <motion.span
        className="strap4"
        initial={{ opacity: 0, letterSpacing: ".6em" }}
        animate={{ opacity: 1, letterSpacing: ".23em" }}
        transition={{ delay: 1.15, duration: 0.55 }}
      >
        Investigation workspace
      </motion.span>
      <button autoFocus onClick={finish}>
        Skip intro
      </button>
    </motion.div>
  );
}
export const toolsList = [
  ["Mule Ring DNA", Fingerprint, "Explore the network fingerprint"],
  ["Case Autopilot", Sparkles, "Draft a report with source records"],
  ["False Positive Shield", ShieldCheck, "Compare transaction patterns"],
  ["Model insights", ChartColumn, "Inspect the scoring assumptions"],
  ["Audit log", History, "Review activity on this device"],
];
export function Toolbox({ open, c }) {
  return (
    <section className="wrapper toolbox" id="insights">
      <div className="overline">{c.id} · Case analysis</div>
      <h2>Investigation tools</h2>
      <div className="deck">
        {toolsList.map(([name, Icon, detail], i) => (
          <motion.button
            initial={{ opacity: 0, y: 24 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.45, delay: i * 0.05, ease }}
            key={name}
            onClick={() => open(name)}
          >
            <Icon />
            <b>{name}</b>
            <span>{detail}</span>
            {!i && <Print c={c} />}
          </motion.button>
        ))}
      </div>
    </section>
  );
}
function Print({ c }) {
  const reduced = useMotionPreference();
  const seed = c.nodes.reduce((s, n) => s + Number(n.id.slice(-2)), 0);
  const arcs = c.txns.flatMap((t, i) =>
    [0, 1, 2].map((j) => {
      let r = 18 + 3.45 * (3 * i + j);
      const pts = Array.from({ length: 161 }, (_, k) => {
        let a = (k * Math.PI) / 80;
        let amp =
          r *
          (1 +
            0.105 * Math.cos(3 * a + seed) +
            0.047 * Math.sin(5 * a + i * 0.12) +
            0.03 * Math.sin(8 * a + j * 0.08));
        return [130 + amp * Math.sin(a), 130 + amp * Math.cos(a)];
      });
      return (
        <motion.path
          key={3 * i + j}
          d={"M" + pts.join(" L") + " Z"}
          fill="none"
          stroke={i < 6 ? "#52dcc6" : "#ffb29e"}
          strokeWidth={j === 0 ? 1.8 : 1}
          strokeOpacity={j === 1 ? 0.46 : 0.92}
          strokeDasharray={
            (t.amount / c.amount) * 100 + " " + (4 + (i % 3) * 3)
          }
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.035 * (3 * i + j) }}
        />
      );
    }),
  );
  return (
    <motion.svg
      className="finger"
      viewBox="0 0 260 260"
      animate={reduced ? {} : { rotate: 360 }}
      transition={{ duration: 70, repeat: Infinity, ease: "linear" }}
      aria-label="Fingerprint of the nine transfers"
    >
      {arcs}
    </motion.svg>
  );
}
function Gauge({ score }) {
  return (
    <div className="gauge">
      <svg viewBox="0 0 80 80">
        <circle
          cx="40"
          cy="40"
          r="35"
          stroke="#e4dcd2"
          fill="none"
          strokeWidth="6"
        />
        <motion.circle
          initial={{ pathLength: 0 }}
          animate={{ pathLength: score / 100 }}
          transition={{ duration: 1, ease }}
          cx="40"
          cy="40"
          r="35"
          stroke="currentColor"
          fill="none"
          strokeWidth="6"
          strokeLinecap="round"
          transform="rotate(-90 40 40)"
        />
      </svg>
      <Count value={score} />
    </div>
  );
}
function Bars({ rows, unit = "" }) {
  return (
    <div className="bars">
      {rows.map(([name, val, text], i) => (
        <div key={name}>
          <div className="between">
            <span>{name}</span>
            <strong>{text || val + unit}</strong>
          </div>
          <div>
            <motion.div
              initial={{ scaleX: 0 }}
              animate={{ scaleX: 1 }}
              transition={{ delay: 0.09 * i, duration: 0.74, ease }}
              style={{
                width: (val / Math.max(...rows.map((r) => r[1]))) * 100 + "%",
              }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}
function Citations({ rows, open }) {
  return (
    <div className="citations">
      {rows.map((t) => (
        <button key={t.id} onClick={() => open(t)}>
          {t.id}
        </button>
      ))}
    </div>
  );
}
function Factors({ node }) {
  const a = node.risk - 22,
    b = Math.round(a * 0.45),
    d = Math.round(a * 0.33);
  return (
    <>
      <h4>SHAP explanation · Illustrative</h4>
      <ExplainFactors
        factors={[
          ["Change in volume", b],
          ["Transfer velocity", d],
          ["Network links", a - b - d],
        ]}
      />
      <small>
        Example contributions above a 22-point baseline. No trained model is
        connected.
      </small>
    </>
  );
}
export function Inspector({ node, c, open, clear, flag, toggle, log }) {
  const source = node.n === 0,
    end = node.n === 7;
  const related = c.nodes.filter((x) => x.device === node.device && x !== node);
  return (
    <motion.aside
      className="inspector"
      initial={{ x: "100%", opacity: 0.5 }}
      animate={{ x: 0, opacity: 1 }}
      exit={{ x: "100%", opacity: 0 }}
      transition={{ duration: 0.38, ease }}
      aria-label="Account details"
    >
      <div className="between">
        <div className="overline">Account profile</div>
        <button title="Close profile" onClick={clear}>
          <X />
        </button>
      </div>
      <div className="between">
        <div>
          <h3>{node.id}</h3>
          <small>{node.role} · Risk out of 100</small>
        </div>
        <Gauge score={node.risk} />
      </div>
      <button
        className={flag ? "solid" : "outline"}
        onClick={() => toggle(node)}
      >
        {flag ? <Check /> : <Flag />}
        {flag ? "Flagged for review" : "Flag for review"}
      </button>
      <h4>Daily {source ? "outflow" : "inflow"}</h4>
      <Bars
        rows={[
          ["30-day average", node.base, money(node.base)],
          ["Case day", node.amount, money(node.amount)],
        ]}
      />
      <h4>Connected device</h4>
      <div className="device">
        <MonitorSmartphone />
        {node.device}
      </div>
      <small>
        {related.length
          ? "Also used by " + related.map((x) => x.id).join(" and ")
          : "No other accounts linked in this case."}
      </small>
      <h4>Evidence summary</h4>
      <p>
        {source
          ? "Three transfers left this account"
          : end
            ? "Three transfers reached this account"
            : "This account passed on the full amount it received"}
        {", totalling " + money(node.amount) + "."}
      </p>
      <Citations rows={node.related} open={open} />
      <Review key={node.id} {...{ node, c, open, log }} />
      <Factors node={node} />
      <button className="link" onClick={() => open("Case Autopilot")}>
        <Sparkles />
        Open Case Autopilot
      </button>
    </motion.aside>
  );
}
function Shield({ c }) {
  const [merchant, M] = useState(false),
    [window, W] = useState(30);
  const ratio = merchant ? [0.03, 0.11, 0.22] : [0.7, 0.89, 1];
  const index = [5, 15, 30].indexOf(window);
  const base = merchant ? c.amount * 0.96 : c.nodes[1].base;
  return (
    <div className="shield">
      <div className="steps">
        {["Flagged pattern", "Merchant pattern"].map((s, i) => (
          <button
            key={s}
            className={merchant === !!i ? "current" : ""}
            onClick={() => M(!!i)}
          >
            {s}
          </button>
        ))}
      </div>
      <p>Compare two synthetic accounts receiving the same amount today.</p>
      <Bars
        key={String(merchant)}
        rows={[
          ["Usual daily inflow", base, money(base)],
          ["Today", c.amount, money(c.amount)],
        ]}
      />
      <div className="between">
        <h4>Funds forwarded</h4>
        <select
          value={window}
          aria-label="Comparison window"
          onChange={(e) => W(+e.target.value)}
        >
          {[5, 15, 30].map((t) => (
            <option value={t} key={t}>
              {t} min
            </option>
          ))}
        </select>
      </div>
      <div className="amount">
        <Count value={Math.round(100 * ratio[index])} />%
      </div>
      <p>
        {money(Math.round(c.amount * ratio[index]))} left within {window}{" "}
        minutes.
      </p>
      <div className="notice">
        {merchant
          ? "Consistent volume and slower outflow reduce concern. Check the merchant’s settlement schedule."
          : "A sharp volume increase and rapid forwarding warrant review. Check linked accounts before escalating."}
      </div>
    </div>
  );
}
function Report({ c, open, log }) {
  const [ready, R] = useState(false);
  const [apiSummary, setApiSummary] = useState(null);
  const [sumErr, setSumErr] = useState("");
  const [loading, setLoading] = useState(false);

  const loadSummary = async () => {
    if (!c?.id) return;
    setLoading(true);
    setSumErr("");
    try {
      const res = await fetchCaseSummary(c.id);
      setApiSummary(res);
    } catch (e) {
      setSumErr(e.message || "Summary generation failed.");
    } finally {
      setLoading(false);
      R(true);
    }
  };

  useEffect(() => {
    if (c?.backendSynced && c?.id) {
      loadSummary();
    } else {
      const t = setTimeout(() => R(true), 300);
      return () => clearTimeout(t);
    }
  }, [c?.id, c?.backendSynced]);

  const rows = report(c);
  const download = () => {
    let a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob(
        [
          [
            "MuleTrace India • " + c.id + " • " + c.date,
            "Synthetic case report for human review",
            "Risk " + c.risk + "/100 · Confidence " + c.confidence + "%",
            ...rows.map(
              (r) =>
                r.text + " [" + r.records.map((t) => t.id).join(", ") + "]",
            ),
            ...c.txns.map((t) =>
              [t.id, t.time + " IST", t.from.id, t.to.id, money(t.amount)].join(
                " | ",
              ),
            ),
          ].join("\n\n"),
        ],
        { type: "text/plain" },
      ),
    );
    a.download = c.id + "-report.txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    log("Downloaded case report");
  };
  return !ready ? (
    <div className="skeleton" role="status">
      Matching source records…
      <i />
      <i />
      <i />
    </div>
  ) : (
    <motion.div
      {...{ initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 } }}
    >
      <div className="between" style={{ marginBottom: 10 }}>
        <div className="notice">
          <FileCheck2 /> {apiSummary ? `Source: ${apiSummary.source}` : `${rows.length} linked transfers`}
        </div>
        {c?.backendSynced && (
          <button className="outline" onClick={loadSummary} disabled={loading}>
            <Sparkles size={14} /> {loading ? "Generating…" : "Generate Summary"}
          </button>
        )}
      </div>
      {sumErr && (
        <div role="alert" className="invalid" style={{ marginBottom: 10 }}>
          {sumErr}
        </div>
      )}
      {apiSummary?.sentences?.length ? (
        apiSummary.sentences.map((s, i) => (
          <div key={i} style={{ marginBottom: 12 }}>
            <h4>Finding {i + 1}</h4>
            <p>{s.text}</p>
            <div style={{ fontSize: 12, color: "var(--muted)" }}>
              Cited IDs: {(s.ids || []).join(", ") || "None"}
            </div>
          </div>
        ))
      ) : (
        rows.map((r, i) => (
          <div key={i}>
            <h4>{["Initial split", "Onward transfers", "Consolidation"][i]}</h4>
            <p>{r.text}</p>
            <Citations rows={r.records} open={open} />
          </div>
        ))
      )}
      <p>
        Review source records before drawing conclusions. This demo assembles
        the report locally.
      </p>
      <ReportButtons {...{ c, log, open }} />
      <button className="link" onClick={download}>
        <Download />
        Download plain text
      </button>
    </motion.div>
  );
}
export function ToolView({ name, c, open, log, history }) {
  const [n, N] = useState(1);
  const [modelMetrics, setModelMetrics] = useState(null);
  const [alertDetails, setAlertDetails] = useState(null);
  const [watchlist, setWatchlist] = useState([]);

  useEffect(() => {
    if (name === "Model insights") {
      fetchModelMetrics().then(setModelMetrics).catch(() => {});
    }
    if (c?.backendSynced && c?.id) {
      fetchAlertDetails(c.id).then(setAlertDetails).catch(() => {});
    }
    if (name === "Mule Ring DNA" || name === "False Positive Shield") {
      fetchWatchlist().then((d) => setWatchlist(d.watchlist || [])).catch(() => {});
    }
  }, [name, c?.id, c?.backendSynced]);

  const ringInfo = alertDetails?.ring || {};
  const innocentList = alertDetails?.innocent || [];

  return (
    <div className="toolview">
      <div className="overline">{c.id} · Synthetic data</div>
      {name === "Mule Ring DNA" && (
        <>
          <div className="dna">
            <Print c={c} />
            <div>
              <strong>3 branches</strong>
              <span>8 accounts</span>
              <span>9 transfers</span>
              <span>{c.duration} elapsed</span>
            </div>
          </div>
          <p>
            Each group of three etched lines represents a transfer. Turquoise
            marks the split and onward hops. Wine-pink marks the merge.
          </p>
          <Comparison c={c} Print={Print} />
          {ringInfo.ring_id ? (
            <>
              <h4>Ring DNA · {ringInfo.ring_id}</h4>
              <p>
                Shape: <b>{ringInfo.shape}</b> · Size: <b>{ringInfo.size}</b> · Depth: <b>{ringInfo.depth}</b>
                {ringInfo.shared_devices?.length ? ` · Shared devices: ${ringInfo.shared_devices.join(", ")}` : ""}
              </p>
            </>
          ) : (
            <p>No multi-account ring cluster detected for this alert yet.</p>
          )}
          {watchlist.length > 0 && (
            <>
              <h4>Sleeper Watchlist ({watchlist.length})</h4>
              <ul>
                {watchlist.slice(0, 5).map((w) => (
                  <li key={w.account_id}>{w.account_id} — {w.reason}</li>
                ))}
              </ul>
            </>
          )}
          <Citations rows={c.txns.slice(6)} open={open} />
          <button
            className="outline"
            onClick={() => open("Network intelligence")}
          >
            <Network />
            Inspect shared links
          </button>
        </>
      )}
      {name === "Case Autopilot" && <Report {...{ c, open, log }} />}
      {name === "False Positive Shield" && (
        <>
          <Shield c={c} />
          <h4>Could this be innocent? ({innocentList.length})</h4>
          {!innocentList.length ? (
            <p>No innocent counter-indicators triggered for {c.accountId || c.id}.</p>
          ) : (
            <ul>
              {innocentList.map((item) => (
                <li key={item.code}><b>{item.code}</b>: {item.text}</li>
              ))}
            </ul>
          )}
        </>
      )}
      {name === "Model insights" && (
        <>
          <p>
            Preview how Isolation Forest and calibrated XGBoost signals would be
            explained for an account.
          </p>
          <div className="between">
            <select
              aria-label="Select account"
              value={n}
              onChange={(e) => N(+e.target.value)}
            >
              {c.nodes.map((x) => (
                <option key={x.id} value={x.n}>
                  {x.id}
                </option>
              ))}
            </select>
            <Gauge key={n} score={c.nodes[n].risk} />
          </div>
          <Factors key={"n" + n} node={c.nodes[n]} />
          <h4>Evidence confidence · {c.confidence}%</h4>
          <p>
            Confidence reflects evidence completeness and agreement between
            signals. Risk reflects suspicious behaviour.
          </p>
          <h4>Validation (Held-out Test Split, Days 25–30)</h4>
          {modelMetrics?.model ? (
            <div>
              <p>
                <b>Model</b>: Precision {(modelMetrics.model.precision * 100).toFixed(1)}% ·
                Recall {(modelMetrics.model.recall * 100).toFixed(1)}% ·
                F1 {(modelMetrics.model.f1 * 100).toFixed(1)}% ·
                False-alert rate {(modelMetrics.model.false_alert_rate * 100).toFixed(1)}%
              </p>
              <p>
                <b>Rules only</b>: Precision {(modelMetrics.rules.precision * 100).toFixed(1)}% ·
                Recall {(modelMetrics.rules.recall * 100).toFixed(1)}% ·
                F1 {(modelMetrics.rules.f1 * 100).toFixed(1)}% ·
                False-alert rate {(modelMetrics.rules.false_alert_rate * 100).toFixed(1)}%
              </p>
            </div>
          ) : (
            <p>Loading live evaluation metrics from backend…</p>
          )}
        </>
      )}
      {name === "Audit log" && (
        <>
          <p>
            Activity in this browser, newest first. The demo keeps up to 100
            events across cases.
          </p>
          {!history.length && <p>No recorded actions yet.</p>}
          {history.map((h, i) => (
            <div className="event" key={i}>
              <History />
              <div>
                {h.text}
                <small>
                  {h.id} · {new Date(h.time).toLocaleString("en-IN")}
                </small>
              </div>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
export function Palette({ c, open, choose, dump }) {
  const [q, Q] = useState(""),
    [ix, I] = useState(0);
  const ref = useRef();
  const items = [
    ...[
      "Overview",
      "Guided demo",
      "Customize overview",
      "Cases",
      "Import data",
      "Settings",
      "Sign in",
      "Onboarding",
    ].map((title, i) => ({
      title,
      Icon: [
        LayoutGrid,
        Presentation,
        LayoutDashboard,
        FolderOpen,
        Upload,
        Settings,
        LogIn,
        Layers,
      ][i],
      run: () => open(title),
    })),
    ...toolsList.map(([title, Icon]) => ({
      title,
      Icon,
      run: () => open(title),
    })),
    ...[
      "Network intelligence",
      "Focus mode",
      "Replay",
      "Evidence vault",
      "Money trail",
      "Export CSV",
    ].map((title, i) => ({
      title,
      Icon: [Network, Moon, Play, Files, Network, Download][i],
      run: () => (i === 5 ? dump() : open(title)),
    })),
    ...cases.flatMap((item) =>
      [item, ...item.nodes, ...item.txns].map((x) => ({
        title: x.id,
        detail: x.nodes
          ? "Case · " + money(x.amount)
          : (x.role || x.stage) + " · " + item.id,
        keywords: [
          x.device,
          x.time,
          x.amount,
          x.from?.id,
          x.to?.id,
          item.date,
          item.beneficiary,
        ].join(" "),
        Icon: FolderOpen,
        run: () => choose(item, x.nodes ? undefined : x),
      })),
    ),
  ].filter((x) =>
    q
      .trim()
      .toLowerCase()
      .split(/\s+/)
      .every((word) =>
        [x.title, x.detail, x.keywords]
          .join(" ")
          .toLowerCase()
          .includes(word.replace(/[₹,]/g, "")),
      ),
  );
  useEffect(() => {
    ref.current?.children[ix]?.scrollIntoView({
      block: "nearest",
      behavior: "instant",
    });
  }, [ix, q]);
  return (
    <div className="palette">
      <input
        autoFocus
        aria-label="Search all cases and tools"
        placeholder="Find tools, cases, accounts or transfers"
        value={q}
        onChange={(e) => {
          Q(e.target.value);
          I(0);
        }}
        onKeyDown={(e) => {
          if (!items.length) return;
          if (e.key === "Enter" && !e.nativeEvent.isComposing) {
            e.preventDefault();
            items[ix].run();
          }
          if (["ArrowUp", "ArrowDown"].includes(e.key)) {
            e.preventDefault();
            I(
              (ix + (e.key === "ArrowUp" ? -1 : 1) + items.length) %
                items.length,
            );
          }
        }}
      />
      <div ref={ref}>
        {items.map(({ title, Icon, detail, run }, i) => (
          <button
            className={"item " + (i === ix ? "chosen" : "")}
            onClick={run}
            key={title}
          >
            <Icon />
            <span>{title}</span>
            <small>{detail || "Action"}</small>
          </button>
        ))}
        {items.length === 0 && (
          <div className="none4">
            <SignalArt />
            <p>No matches found.</p>
          </div>
        )}
      </div>
    </div>
  );
}
