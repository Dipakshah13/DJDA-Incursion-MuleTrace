import { Filters, SignalArt } from "./Actions";
import { matches, initialFilters } from "./investigation";
import { Presentation, LayoutDashboard, Box, Waypoints } from "lucide-react";
import { useMotionPreference } from "./motionPreference";
import { WireModel } from "./Controls";
import React, { lazy, Suspense, useState, useRef, useEffect } from "react";
import { motion, useReducedMotion, AnimatePresence } from "framer-motion";
import {
  FolderOpen,
  ChevronDown,
  ChevronRight,
  Upload,
  CalendarDays,
  Search,
  ScanLine,
  SlidersHorizontal,
  Play,
  Network,
  Files,
  X,
  FileUp,
  FileCheck2,
  Focus,
  Download,
  AlertCircle,
  Check,
  Flag,
  Landmark,
  GitBranch,
  Activity,
  ShieldAlert,
  Layers,
  CheckCircle2,
  MousePointer2,
  UsersRound,
} from "lucide-react";
import { cases, money } from "./data";
import { Count } from "./Tools";
import Graph from "./Graph";
import { saveFile } from "./exports";
import { LocalSource, sample } from "./adapter";
import { syncFileToBackend, loadDemoDataset } from "./api";
const Explore = lazy(() => import("./Explore"));
const Charts = lazy(() => import("./Charts"));
const ease = [0.2, 0.85, 0.2, 1];
export function Loading() {
  return (
    <div className="skeleton" role="status">
      Loading workspace…
      <i />
      <i />
      <i />
    </div>
  );
}
const TrailMotion = lazy(() => import("./TrailMotion"));
export function MotionLayer(props) {
  return !props.reduce && ["Overview", "Money trail"].includes(props.page) ? (
    <Suspense fallback={null}>
      <TrailMotion {...props} />
    </Suspense>
  ) : null;
}
function ChartSlot({ rows }) {
  const ref = useRef();
  const [ready, load] = useState(false);
  useEffect(() => {
    if (!window.IntersectionObserver) {
      load(true);
      return;
    }
    const watch = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          load(true);
          watch.disconnect();
        }
      },
      { rootMargin: "120px" },
    );
    watch.observe(ref.current);
    return () => watch.disconnect();
  }, []);
  return (
    <div ref={ref} style={{ minHeight: 189 }}>
      {ready && (
        <Suspense fallback={<Loading />}>
          <Charts cases={rows} />
        </Suspense>
      )}
    </div>
  );
}
export const statusList = ["Needs review", "In review", "Reviewed"];
export function Status({ c, status, update }) {
  return (
    <select
      className={
        "status st" + statusList.indexOf(status[c.id] || statusList[0])
      }
      aria-label={"Review status for " + c.id}
      value={status[c.id] || statusList[0]}
      onChange={(e) => update(c, e.target.value)}
    >
      {statusList.map((x) => (
        <option key={x}>{x}</option>
      ))}
    </select>
  );
}
function Trend({ index }) {
  const colors = ["#009587", "#0d9488", "#91274b", "#008d81"];
  const shapes = [
    "M1 36 9 33 16 27 25 30 31 21 38 25 50 17 59 22 66 14 72 15 82 7 90 12 99 4",
    "M1 34 12 24 22 29 33 19 45 22 54 7 67 21 79 8 87 13 99 5",
    "M1 35 12 33 19 23 33 26 42 18 56 23 64 14 73 16 83 6 90 10 99 4",
    "M1 33 15 24 27 30 38 19 49 25 57 15 67 24 81 17 89 19 99 8",
  ];
  const id = React.useId(),
    d = shapes[index],
    h = colors[index];
  return (
    <svg viewBox="0 0 100 42" className="trend" aria-hidden="true">
      {index === 1 ? (
        [14, 20, 10, 26, 16, 30, 23, 19, 35, 28, 36, 22, 32, 39].map((x, i) => (
          <motion.rect
            key={i}
            x={i * 7 + 2}
            y={40 - x}
            width="4"
            rx="2"
            height={x}
            fill={h}
            opacity={i % 3 ? 0.8 : 0.45}
            initial={{ scaleY: 0 }}
            animate={{ scaleY: 1 }}
            transition={{ delay: 0.07 * i, duration: 0.5 }}
            style={{ transformOrigin: "bottom" }}
          />
        ))
      ) : (
        <>
          <defs>
            <linearGradient id={id} x2="0" y2="1">
              <stop stopColor={h} stopOpacity=".26" />
              <stop offset="1" stopColor={h} stopOpacity="0" />
            </linearGradient>
          </defs>
          <path d={d + " V42 H1Z"} fill={"url(#" + id + ")"} />
          <motion.path
            d={d}
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 1.4, ease }}
            stroke={h}
            strokeWidth="2.1"
            fill="none"
            strokeLinejoin="round"
          />
        </>
      )}
    </svg>
  );
}
function Summary({ rows }) {
  const stats = [
    ["Amount traced", rows.reduce((v, c) => v + c.amount, 0), Landmark],
    ["Linked accounts", rows.length * 8, UsersRound],
    ["High-risk cases", rows.filter((c) => c.risk >= 80).length, ShieldAlert],
    ["Transfers", rows.length * 9, GitBranch],
  ];
  return (
    <section className="globalstats" aria-label="Investigation totals">
      {stats.map(([label, n, I], i) => (
        <motion.div
          key={label}
          initial={{ y: 10, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          transition={{ delay: i * 0.08, duration: 0.5, ease }}
        >
          <div>
            <span>
              <I />
              {label}
            </span>
            <b>
              <Count currency={i === 0} value={n} />
            </b>
          </div>
          <Trend index={i} />
        </motion.div>
      ))}
    </section>
  );
}
export function Overview({
  c,
  selectCase,
  open,
  choose,
  vertical,
  status,
  update,
  flags,
  prefs,
}) {
  const widgets = prefs.widgets || {},
    reduced = useMotionPreference();
  const [ring, Ring] = useState(false);
  const [range, R] = useState(3);
  const rows = cases.slice(0, range);
  const active = rows.indexOf(c);
  return (
    <div className="wrapper hub">
      <div className="between pageTitle">
        <h1>Intelligence overview</h1>
        <div className="overviewTools4">
          <label className="rangev">
            <CalendarDays />
            <select
              aria-label="Case date range"
              value={range}
              onChange={(e) => {
                R(+e.target.value);
                selectCase(cases[0]);
              }}
            >
              <option value="3">26 – 28 Dec 2026</option>
              <option value="2">27 – 28 Dec 2026</option>
              <option value="1">28 Dec 2026</option>
            </select>
            <ChevronDown />
          </label>
          <button
            className="outline icon4"
            aria-label="Customize overview"
            title="Customize overview"
            onClick={() => open("Customize overview")}
          >
            <LayoutDashboard />
          </button>
          <button
            className="outline import4"
            aria-label="Import data"
            title="Import data"
            onClick={() => open("Import data")}
          >
            <Upload />
            <span>Import data</span>
          </button>
          <button className="solid" onClick={() => choose(c, "Guided demo")}>
            <Presentation />
            Present
          </button>
        </div>
      </div>
      {widgets.summary !== false && <Summary rows={rows} />}
      <div
        className={
          "featureGrid" +
          (widgets.priority === false ? " single4" : "") +
          (widgets.summary === false ? " spaced4" : "")
        }
      >
        <motion.div
          className={"paper preview" + (ring ? " isRing4" : "")}
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.63, ease }}
        >
          <div className="between featureHead">
            <div className="flex items-center gap-3">
              <h3>{ring ? "Ring DNA" : "Money trail"}</h3>
              <span className="chip3">{c.id}</span>
            </div>
            <div className="sceneTools4">
              <button
                className="outline"
                onClick={() => Ring(!ring)}
                aria-pressed={ring}
                aria-label={ring ? "Show network" : "Show 3D ring"}
              >
                {ring ? <Waypoints /> : <Box />}
                {ring ? "Flow" : "3D"}
              </button>
              <button
                className="outline"
                onClick={() => {
                  choose(c, "Replay");
                }}
              >
                <Play size={15} fill="currentColor" />
                Replay
              </button>
            </div>
          </div>
          <div
            className="art"
            onPointerMove={(e) => {
              if (reduced) return;
              const r = e.currentTarget.getBoundingClientRect();
              e.currentTarget.style.setProperty(
                "--dx",
                ((e.clientX - r.left) / r.width - 0.5) * 13 + "px",
              );
              e.currentTarget.style.setProperty(
                "--dy",
                ((e.clientY - r.top) / r.height - 0.5) * 13 + "px",
              );
            }}
          >
            <div className="flat4" inert={ring}>
              {" "}
              <Graph
                key={c.id}
                vertical={vertical}
                c={c}
                select={(x) => choose(c, x)}
                paused={ring}
              />
            </div>
            <AnimatePresence>
              {ring && (
                <motion.div
                  className="wire4"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: reduced ? 0 : 0.36 }}
                >
                  <WireModel c={c} morph vertical={vertical} />
                </motion.div>
              )}
            </AnimatePresence>
          </div>
          <div className="between featureFoot">
            {ring ? (
              <button
                className="link"
                onClick={() => choose(c, "Mule Ring DNA")}
              >
                <Layers />
                Compare rings
              </button>
            ) : (
              <div className="legend">
                <span>Source</span>
                <span>Intermediary</span>
                <span>Destination</span>
              </div>
            )}
            <button className="solid" onClick={() => choose(c)}>
              <ScanLine />
              Investigate case
            </button>
          </div>
        </motion.div>
        {widgets.priority !== false && (
          <motion.div
            className="paper priorities"
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.63, ease, delay: 0.12 }}
          >
            <div className="between">
              <h3>Priority cases</h3>
              <button className="link" onClick={() => open("Cases")}>
                View all
              </button>
            </div>
            <div className="priorityList">
              {rows.map((x, i) => (
                <button
                  key={x.id}
                  className={active === i ? "active" : ""}
                  aria-pressed={i === active}
                  onClick={() => selectCase(x)}
                  onDoubleClick={() => choose(x)}
                >
                  <div className={"riskdial " + (x.risk < 80 ? "med" : "")}>
                    <svg viewBox="0 0 48 48">
                      <circle
                        cx="24"
                        cy="24"
                        r="20"
                        stroke="currentColor"
                        opacity=".14"
                      />
                      <motion.circle
                        cx="24"
                        cy="24"
                        r="20"
                        stroke="currentColor"
                        strokeLinecap="round"
                        transform="rotate(-90 24 24)"
                        initial={{ pathLength: 0 }}
                        animate={{ pathLength: x.risk / 100 }}
                        transition={{ duration: 1.1, ease }}
                      />
                    </svg>
                    {x.risk}
                  </div>
                  <div>
                    <b>{x.id}</b>
                    <small>
                      {x.date.slice(0, 6)} · {x.time} IST
                    </small>
                  </div>
                  <div>
                    <b>{money(x.amount)}</b>
                    <small>{status[x.id] || "Needs review"}</small>
                  </div>
                </button>
              ))}
            </div>
            <div className="between deviceInfo">
              <span>{c.duration} elapsed</span>
              <button onClick={() => choose(c, "Mule Ring DNA")}>
                <Layers />
                Ring DNA
              </button>
            </div>
          </motion.div>
        )}
      </div>
      <motion.div
        initial={reduced ? false : { opacity: 0, y: 15 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        transition={{ duration: 0.52, ease }}
        className={
          "v3enter chartRow" +
          (widgets.activity === false || widgets.queue === false
            ? " single4"
            : "")
        }
      >
        {widgets.activity !== false && (
          <div className="paper block3">
            <div className="between">
              <h3>Transfer activity</h3>
              <span className="meta">Synthetic data · IST</span>
            </div>
            <ChartSlot rows={rows} />
          </div>
        )}
        {widgets.queue !== false && (
          <div className="paper block3">
            <div className="between">
              <h3>Review queue</h3>
              <span className="chip3">
                {rows.filter((x) => status[x.id] !== "Reviewed").length} open
              </span>
            </div>
            {rows.map((x) => (
              <div key={x.id} className="between reviewrow">
                <button onClick={() => choose(x)}>
                  {x.id}
                  {x.nodes.some((n) => flags.includes(n.id)) && <Flag />}
                </button>
                <Status {...{ c: x, status, update }} />
              </div>
            ))}
          </div>
        )}
      </motion.div>
    </div>
  );
}
export function Explorer({ choose, open, flags, status, update }) {
  const [term, Q] = useState(""),
    [filter, F] = useState("All cases"),
    [order, O] = useState("Risk score");
  const [filters, set] = useState(initialFilters);
  const reset = () => {
    set(initialFilters);
    F("All cases");
    Q("");
    O("Risk score");
  };
  const data = cases
    .filter(
      (c) =>
        matches(c, term, filters) &&
        (filter === "All cases" ||
          (filter === "Flagged"
            ? c.nodes.some((n) => flags.includes(n.id))
            : filter === "High risk"
              ? c.risk >= 80
              : filter === (status[c.id] || "Needs review"))),
    )
    .sort((a, b) =>
      order === "Amount"
        ? b.amount - a.amount
        : order === "Confidence"
          ? b.confidence - a.confidence
          : b.risk - a.risk,
    );
  return (
    <div className="wrapper hub">
      <div className="pageTitle between">
        <h1>Case explorer</h1>
        <button className="solid" onClick={() => open("Import data")}>
          <Upload />
          Import data
        </button>
      </div>
      <div className="filterrow">
        <label>
          <Search />
          <input
            type="search"
            value={term}
            onChange={(e) => Q(e.target.value)}
            aria-label="Search cases"
            placeholder="Case, account, device or transfer"
          />
        </label>
        <select
          aria-label="Filter cases"
          value={filter}
          onChange={(e) => F(e.target.value)}
        >
          {["All cases", "High risk", "Flagged", ...statusList].map((t) => (
            <option key={t}>{t}</option>
          ))}
        </select>
        <select
          aria-label="Sort cases"
          value={order}
          onChange={(e) => O(e.target.value)}
        >
          {["Risk score", "Amount", "Confidence"].map((t) => (
            <option value={t} key={t}>
              Sort by {t.toLowerCase()}
            </option>
          ))}
        </select>
      </div>
      <Filters {...{ filters, set, reset }} />
      <div className="paper caselist">
        <div className="caserow rowhead">
          <span>Case / Date</span>
          <span>Amount traced</span>
          <span>Risk score</span>
          <span>Confidence</span>
          <span>Review status</span>
          <span />
        </div>
        {data.map((c) => (
          <div className="caserow" key={c.id}>
            <button onClick={() => choose(c)}>
              <b>
                {c.id}
                {c.nodes.some((n) => flags.includes(n.id)) && <Flag />}
              </b>
              <small>{c.date}</small>
            </button>
            <b>{money(c.amount)}</b>
            <div>
              <span className={"riskTag " + (c.risk < 80 ? "medium" : "")}>
                {c.risk} · {c.risk >= 80 ? "High" : "Medium"}
              </span>
            </div>
            <div className="conf3">
              <i style={{ "--score": c.confidence + "%" }} />
              {c.confidence}%
            </div>
            <Status {...{ c, status, update }} />
            <button className="outline" onClick={() => choose(c)}>
              Open case
            </button>
          </div>
        ))}
        {!data.length && (
          <div className="empty">
            <SignalArt />
            <h3>No matching cases</h3>
            <button className="link" onClick={reset}>
              Clear filters
            </button>
          </div>
        )}
      </div>
      <div className="under">
        <span>
          {data.length} of {cases.length} synthetic cases
        </span>
        <span>Review status is saved on this device.</span>
      </div>
    </div>
  );
}
export function Importer({ dataset, setDataset, onBackendSync }) {
  const [error, E] = useState(""),
    [busy, B] = useState(false),
    [drag, D] = useState(false),
    ref = useRef();
  const load = async (f) => {
    if (!f || busy) return;
    E("");
    B(true);
    try {
      setDataset(await new LocalSource(f).load());
      const synced = await syncFileToBackend(f);
      if (synced?.ok && synced.cases && onBackendSync) {
        onBackendSync(synced.cases);
      } else if (synced && !synced.ok) {
        E(synced.error || "Backend sync failed.");
      }
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  };
  const loadDemo = async () => {
    if (busy) return;
    E("");
    B(true);
    try {
      const { casesRes, transactions } = await loadDemoDataset();
      const rows = transactions.map((t) => ({
        transaction_id: t.transaction_id,
        sender_id: t.sender_account,
        receiver_id: t.receiver_account,
        amount: t.amount,
        timestamp: t.timestamp,
        channel: t.channel,
        device_id: t.device_id,
        remarks: t.remarks,
      }));
      const accounts = Array.from(
        new Set(rows.flatMap((r) => [r.sender_id, r.receiver_id])),
      );
      setDataset({
        title: "data/generated/transactions.csv (Demo Slice)",
        rows,
        accounts,
      });
      if (casesRes?.ok && casesRes.cases && onBackendSync) {
        onBackendSync(casesRes.cases);
      }
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  };
  return (
    <div className="wrapper hub">
      <div className="pageTitle between">
        <h1>Import data</h1>
        <button
          className="outline"
          onClick={() => saveFile("MuleTrace-sample.csv", sample, "text/csv")}
        >
          <Download />
          Example CSV
        </button>
      </div>
      {!dataset ? (
        <div className="paper block3">
          <div
            className={"dropzone " + (drag ? "drag" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              D(true);
            }}
            onDragLeave={() => D(false)}
            onDrop={(e) => {
              e.preventDefault();
              D(false);
              load(e.dataTransfer.files[0]);
            }}
          >
            <FileUp />
            <h3>
              {busy ? "Validating transfers…" : "Drop a CSV or JSON file here"}
            </h3>
            <p>Use synthetic data only. Files stay in this browser tab.</p>
            <input
              ref={ref}
              type="file"
              hidden
              accept=".csv,.json"
              onChange={(e) => {
                load(e.target.files[0]);
                e.target.value = "";
              }}
            />
            <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
              <button
                className="solid"
                onClick={() => ref.current.click()}
                disabled={busy}
              >
                Choose file
              </button>
              <button
                className="outline"
                type="button"
                onClick={loadDemo}
                disabled={busy}
              >
                {busy ? "Loading…" : "Load Demo Dataset (1-Click)"}
              </button>
            </div>
            {error && (
              <div role="alert" className="invalid">
                <SignalArt error />
                {error}
              </div>
            )}
          </div>
          <h3>Required fields</h3>
          <p className="fields">
            transaction_id, sender_id, receiver_id, amount, timestamp
          </p>
          <p>
            Enter amounts in INR and use ISO timestamps with a time zone. Limit
            each file to 1,000 records and 2 MB. Import builds a local graph
            preview without assigning risk scores.
          </p>
        </div>
      ) : (
        <>
          <div className="between importHead">
            <h3 className="flex items-center gap-2">
              <FileCheck2 />
              {dataset.title}
            </h3>
            <button onClick={() => setDataset(null)} className="outline">
              Clear preview
            </button>
          </div>
          <div className="notice">
            {dataset.rows.length} validated transfers ·{" "}
            {dataset.accounts.length} accounts · Session only
          </div>
          <Suspense fallback={<Loading />}>
            <Explore dataset={dataset} />
          </Suspense>
          <div className="paper importrows" data-lenis-prevent>
            {dataset.rows.map((t) => (
              <div key={t.transaction_id}>
                <b>{t.transaction_id}</b>
                <span>
                  {t.sender_id} to {t.receiver_id}
                </span>
                <span>{t.timestamp}</span>
                <b>{money(t.amount)}</b>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
