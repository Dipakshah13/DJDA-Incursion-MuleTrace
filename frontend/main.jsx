import { MotionPreference, useMotionPreference } from "./motionPreference";
import React, { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  motion,
  AnimatePresence,
  MotionConfig,
  useScroll,
  useMotionValueEvent,
  useReducedMotion,
  useSpring,
  useTransform,
} from "framer-motion";
import {
  LayoutGrid,
  FolderOpen,
  Files,
  Search,
  Bell,
  ChevronDown,
  Download,
  Play,
  Network,
  SlidersHorizontal,
  Maximize,
  Minimize,
  Minus,
  Plus,
  Scan,
  ChartNoAxesGantt,
  X,
  Check,
  ChevronRight,
  Clock3,
  Pause,
  RotateCcw,
  UserRound,
  Mouse,
  ShieldCheck,
} from "lucide-react";
import "@fontsource-variable/manrope/index.css";
import "@fontsource/instrument-serif/latin-400-italic.css";
import Graph from "./Graph";
import { money, cases, exportCase } from "./data";
import { fetchBackendCases } from "./api";
import "./style.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import {
  Layers,
  Moon,
  Sun,
  Sparkles,
  ScanLine,
  Fingerprint,
  Microscope,
  PanelRightClose,
  Command,
} from "lucide-react";
import {
  Intro,
  Count,
  Palette,
  Inspector,
  ToolView,
  toolsList,
  Toolbox,
} from "./Tools";
import "./v2.css";
import "./utilities.css";
import "./v3.css";
import {
  Overview,
  Explorer,
  Importer,
  MotionLayer,
  Loading,
  Status,
} from "./Workspace";
import { Preferences, Welcome, Alerts, defaults } from "./Controls";
import {
  Settings,
  Upload,
  LogIn,
  Lightbulb,
  GitBranch,
  PanelTopOpen,
} from "lucide-react";
import { Edits, useEdits, LayoutOptions, UndoBar } from "./Actions";
import { RescueView } from "./Rescue";
import { SandboxView } from "./Sandbox";
import { SecurityView } from "./SecurityBar";
import { Presentation, LayoutDashboard, Redo2, Undo2 } from "lucide-react";
import { flushSync } from "react-dom";
import "./studio.css";
const Studio = React.lazy(() => import("./Studio"));
const Explore = React.lazy(() => import("./Explore"));
const routes = [
  "Overview",
  "Cases",
  "Rescue",
  "Sandbox",
  "Security",
  "Money trail",
  "Evidence vault",
  "Import data",
  "Network intelligence",
];
const slug = (x) => x.toLowerCase().replaceAll(" ", "-");
const locationPage = () =>
  routes.find((r) => slug(r) === location.hash.slice(1).split("/")[0]) ||
  "Overview";
const locationCase = () =>
  cases.find((x) => x.id === location.hash.split("/")[1]) || cases[0];

const ease = [0.18, 0.9, 0.22, 1];
const rise = {
  initial: { y: 18, opacity: 0 },
  animate: { y: 0, opacity: 1 },
  transition: { duration: 0.6, ease },
};
function Logo() {
  return (
    <a className="logo" href="#overview" aria-label="MuleTrace home">
      <svg
        viewBox="0 0 49 42"
        width="45"
        height="41"
        fill="none"
        strokeWidth="6.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M5 33V9L23 28L41 9V33" stroke="#212e2b" />
        <path d="M5 33L23 14L41 33" stroke="#019e90" />
        <circle cx="23" cy="14" r="4.8" fill="#019e90" stroke="none" />
      </svg>
      MuleTrace
    </a>
  );
}
function Spark({ points, color, bars }) {
  const id = React.useId();
  return (
    <svg className="spark" viewBox="0 0 94 40" aria-hidden fill="none">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop stopColor={color} stopOpacity=".25" />
          <stop offset="1" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      {bars ? (
        points.map((h, i) => (
          <motion.rect
            key={i}
            x={i * 7}
            width="4.5"
            rx="2"
            y={38 - h}
            height={h}
            fill={color}
            opacity={i % 3 ? 0.9 : 0.47}
            initial={{ scaleY: 0 }}
            animate={{ scaleY: 1 }}
            style={{ transformOrigin: "bottom" }}
            transition={{ delay: i * 0.03, duration: 0.5 }}
          />
        ))
      ) : (
        <>
          <path d={points + " L92 40 H0 Z"} fill={"url(#" + id + ")"} />
          <motion.path
            d={points}
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 1.25, ease }}
            stroke={color}
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </>
      )}
    </svg>
  );
}
function Stats({ c }) {
  return (
    <motion.div
      className="stats"
      {...rise}
      transition={{ delay: 0.09, duration: 0.64, ease }}
    >
      <div>
        <div>
          Amount traced
          <b>
            <Count currency value={c.amount} />
          </b>
        </div>
        <Spark
          points="M1 32L9 27L16 29L23 19L31 24L40 17L48 20L56 8L64 17L72 13L78 16L92 3"
          color="#04988a"
        />
      </div>
      <div>
        <div>
          Linked accounts
          <b>
            <Count value={c.nodes.length} />
          </b>
        </div>
        <Spark
          points={[8, 18, 12, 24, 14, 22, 29, 18, 24, 32, 19, 30, 36]}
          color="#159f91"
          bars
        />
      </div>
      <div>
        <div>
          Risk score
          <b className="wine">
            <Count value={c.risk} />
            <small>/100</small>
            <span className="badge">{c.risk >= 80 ? "High" : "Medium"}</span>
          </b>
        </div>
        <Spark
          points="M2 34L12 30L21 32L31 25L39 26L49 18L57 23L68 12L76 15L84 7L92 5"
          color="#932649"
        />
      </div>
      <div>
        <div>
          Evidence confidence
          <b>
            <Count value={c.confidence} />%
          </b>
        </div>
        <svg className="ring" width="51" height="51" viewBox="0 0 52 52">
          <circle
            cx="26"
            cy="26"
            r="22"
            fill="none"
            stroke="#dfdfd1"
            strokeWidth="5"
          />
          <motion.circle
            initial={{ pathLength: 0 }}
            animate={{ pathLength: c.confidence / 100 }}
            transition={{ duration: 1.2, ease }}
            cx="26"
            cy="26"
            r="22"
            transform="rotate(-90 26 26)"
            fill="none"
            stroke="#079d8f"
            strokeWidth="5"
            strokeLinecap="round"
          />
          <ShieldCheck x="15" y="15" width="22" color="#017b70" />
        </svg>
      </div>
    </motion.div>
  );
}
function IconBtn({ title, children, ...props }) {
  return (
    <button title={title} aria-label={title} {...props}>
      {children}
    </button>
  );
}
function Rows({ rows, open }) {
  return (
    <div className="rows">
      {rows.map((t, i) => (
        <motion.button
          initial={{ opacity: 0, y: 12 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.35, delay: i * 0.025 }}
          className="row"
          key={t.id}
          onClick={() => open(t)}
        >
          <span className="rowid">
            {t.id}
            <small>{t.time} IST</small>
          </span>
          <span className="route">
            {t.from.id}
            <ChevronRight size={16} />
            {t.to.id}
          </span>
          <span className="stage">{t.stage}</span>
          <b>{money(t.amount)}</b>
          <ChevronRight size={17} />
        </motion.button>
      ))}
    </div>
  );
}
function MapView({
  log,
  c,
  vertical,
  open,
  full,
  setFull,
  dark,
  night,
  links,
  setLinks,
  node,
  inspect,
  flags,
  toggle,
}) {
  const [view, V] = useState("Network"),
    [z, Z] = useState(1),
    [filter, F] = useState(false),
    [focus, S] = useState(-1),
    [labels, L] = useState(true);
  const reset = () => {
    Z(1);
    S(-1);
    L(true);
    setLinks(false);
    inspect(null);
  };
  useEffect(() => {
    function esc(e) {
      if (e.key === "Escape" && filter) {
        F(false);
        e.stopPropagation();
      }
    }
    const net = () => {
      V("Network");
      S(-1);
      Z(1);
      L(true);
      F(false);
    };
    window.addEventListener("mt-network", net);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("keydown", esc);
      window.removeEventListener("mt-network", net);
    };
  }, [filter]);
  return (
    <motion.section
      {...rise}
      transition={{ duration: 0.65, delay: 0.14, ease }}
      className={
        "map " +
        (full ? "full " : "") +
        (dark ? "dark " : "") +
        (node ? "inspect" : "")
      }
      onPointerMove={(e) => {
        if (e.pointerType === "mouse") {
          let a = e.currentTarget,
            r = a.getBoundingClientRect();
          a.style.setProperty("--mx", e.clientX - r.left + "px");
          a.style.setProperty("--my", e.clientY - r.top + "px");
        }
      }}
      aria-label="Account network"
    >
      <div className="mapmain" inert={vertical && node ? true : undefined}>
        <div className="mapbar">
          <div className="segment">
            {[Network, ChartNoAxesGantt].map((I, i) => {
              let name = i ? "Timeline" : "Network";
              return (
                <button
                  key={name}
                  className={view === name ? "on" : ""}
                  onClick={() => {
                    V(name);
                    inspect(null);
                    F(false);
                  }}
                >
                  {view === name && (
                    <motion.i
                      layoutId="view"
                      transition={{
                        type: "spring",
                        stiffness: 420,
                        damping: 34,
                      }}
                    />
                  )}
                  <I size={17} />
                  {name}
                </button>
              );
            })}
          </div>
          <div className="tools">
            <button
              className={"outline layers " + (links ? "active" : "")}
              title="Shared devices and beneficiaries"
              aria-pressed={links}
              aria-label="Shared links"
              onClick={() => {
                V("Network");
                S(-1);
                setLinks(!links);
              }}
            >
              <Layers />
              <span>Shared links</span>
            </button>
            <button
              className={"outline " + (focus !== -1 || !labels ? "active" : "")}
              onClick={() => F(!filter)}
              aria-label="Filters"
            >
              <SlidersHorizontal size={16} />
              <span>Filters</span>
            </button>
            <IconBtn
              title={dark ? "Exit focus mode" : "Focus mode"}
              className="outline square"
              onClick={() => {
                night(!dark);
                setFull(!dark);
                V("Network");
              }}
            >
              {dark ? <Sun /> : <Moon />}
            </IconBtn>
            <IconBtn
              title={full ? "Exit fullscreen" : "Fullscreen"}
              className="outline square"
              onClick={() => {
                setFull(!full);
                night(false);
              }}
            >
              {full ? <Minimize /> : <Maximize />}
            </IconBtn>
          </div>
        </div>
        <AnimatePresence>
          {filter && (
            <>
              <div className="dismiss" onClick={() => F(false)} />
              <motion.div
                className="popover"
                {...rise}
                transition={{ duration: 0.2 }}
                exit={{ opacity: 0, y: -8 }}
              >
                <div className="between">
                  <strong>Trace a branch</strong>
                  <button className="link" onClick={reset}>
                    Reset
                  </button>
                </div>
                {[
                  "All branches",
                  ...c.nodes
                    .slice(1, 4)
                    .map((n) => n.id + " · " + money(n.amount)),
                ].map((x, i) => (
                  <button
                    key={i}
                    onClick={() => {
                      S(i - 1);
                      if (i) setLinks(false);
                      inspect(null);
                      F(false);
                    }}
                  >
                    {x}
                    {focus === i - 1 && <Check size={16} />}
                  </button>
                ))}
                {view === "Network" && (
                  <label>
                    <input
                      type="checkbox"
                      checked={labels}
                      onChange={() => L(!labels)}
                    />{" "}
                    Account labels
                  </label>
                )}
              </motion.div>
            </>
          )}
        </AnimatePresence>
        {view === "Network" ? (
          <>
            <div className="viewport">
              <motion.div
                className="zoom"
                key={z === 1 ? "reset" : "drag"}
                drag={z > 1}
                dragMomentum={false}
                dragConstraints={{
                  left: -350 * (z - 1),
                  right: 350 * (z - 1),
                  top: -180 * (z - 1),
                  bottom: 180 * (z - 1),
                }}
                initial={false}
                animate={{ scale: z }}
                transition={{ type: "spring", stiffness: 230, damping: 30 }}
              >
                <Graph
                  c={c}
                  vertical={vertical}
                  select={(x) => {
                    S(-1);
                    inspect(x);
                    Z(1);
                  }}
                  links={links}
                  selected={node?.n}
                  focus={focus}
                  labels={labels}
                />
              </motion.div>
            </div>
            <div className="mapfoot">
              <div className="legend">
                {["Source", "Intermediary", "Destination"].map((s) => (
                  <span key={s}>{s}</span>
                ))}
              </div>
              <div className="zoomtools">
                <IconBtn
                  title="Zoom out"
                  disabled={z <= 0.75}
                  onClick={() => Z(z - 0.25)}
                >
                  <Minus />
                </IconBtn>
                <button onClick={() => Z(1)} title="Reset zoom">
                  {z * 100}%
                </button>
                <IconBtn
                  title="Zoom in"
                  disabled={z >= 2}
                  onClick={() => Z(z + 0.25)}
                >
                  <Plus />
                </IconBtn>
                <IconBtn title="Fit network" onClick={() => Z(1)}>
                  <Scan />
                </IconBtn>
              </div>
            </div>
          </>
        ) : (
          <div className="timeline">
            <Rows
              rows={c.txns.filter((_, i) => focus === -1 || i % 3 === focus)}
              open={open}
            />
          </div>
        )}
      </div>
      <AnimatePresence>
        {node && (
          <Inspector
            key={node.id}
            node={node}
            c={c}
            clear={() => inspect(null)}
            open={open}
            flag={flags.includes(node.id)}
            log={log}
            toggle={toggle}
          />
        )}
      </AnimatePresence>
    </motion.section>
  );
}
function Replay({ c, vertical, close, open }) {
  const reduced = useMotionPreference();
  const [index, S] = useState(0),
    [play, P] = useState(!reduced),
    [speed, U] = useState(1),
    [track, Track] = useState(true);
  const step = Math.ceil(index / 3);
  useEffect(() => {
    if (!play) return;
    const t = setTimeout(() => {
      if (index === 9) P(false);
      else S(index + 1);
    }, 1350 / speed);
    return () => clearTimeout(t);
  }, [index, play, speed]);
  const seek = (i) => {
    P(false);
    S(i);
  };
  const t = c.txns[index - 1];
  return (
    <div className="replay">
      <div className="between">
        <div className="overline">{c.id} · Trail replay</div>
        <div className="replayActions4">
          {!reduced && (
            <button aria-pressed={track} onClick={() => Track(!track)}>
              <Scan />
              Follow
            </button>
          )}
          <button
            aria-label="Guided demo"
            title="Guided demo"
            onClick={() => open("Guided demo")}
          >
            <Presentation />
          </button>
          <IconBtn title="Close replay" onClick={close}>
            <X />
          </IconBtn>
        </div>
      </div>
      <motion.h2 key={step} {...rise} transition={{ duration: 0.3 }}>
        {
          [
            "Source account",
            "Funds split three ways",
            "Three onward transfers",
            "Funds converge",
          ][step]
        }
      </motion.h2>
      <Graph
        c={c}
        vertical={vertical}
        stage={step}
        story
        labels
        paused={!play}
        speed={speed}
        upto={index}
        camera={index}
        tracking={track}
      />
      <div className="between playtime">
        <span>
          {t ? t.time : c.time + ":00"} IST · {index}/9
        </span>
        {t && (
          <button onClick={() => open(t)}>
            {t.id} · {money(t.amount)}
            <ChevronRight />
          </button>
        )}
      </div>
      <input
        type="range"
        min="0"
        max="9"
        step="1"
        value={index}
        aria-label="Transaction position"
        onChange={(e) => seek(Number(e.target.value))}
      />
      <div className="replayfoot">
        <IconBtn
          className="solid"
          title={play ? "Pause" : index === 9 ? "Replay" : "Play"}
          onClick={() => {
            if (!play && index === 9) S(0);
            P(!play);
          }}
        >
          {play ? <Pause /> : index === 9 ? <RotateCcw /> : <Play />}
        </IconBtn>
        {["Source", "Split", "Hop", "Merge"].map((s, i) => (
          <button
            key={s}
            className={i <= step ? "played" : ""}
            onClick={() => seek(i * 3)}
          >
            {s}
          </button>
        ))}
        <select
          aria-label="Playback speed"
          value={speed}
          onChange={(e) => U(+e.target.value)}
        >
          {[0.5, 1, 1.5, 2].map((s) => (
            <option key={s} value={s}>
              {s}×
            </option>
          ))}
        </select>
      </div>
    </div>
  );
}
function Lines({ progress, reduce }) {
  const shift = useTransform(progress, [0, 1], [-120, 120]);
  const angle = useTransform(progress, [0, 1], [-5, 5]);
  return (
    <motion.svg
      aria-hidden
      className="lines"
      viewBox="0 0 1600 800"
      preserveAspectRatio="none"
      style={reduce ? {} : { x: shift, rotate: angle }}
    >
      {Array.from({ length: 32 }, (_, i) => (
        <g fill="none" stroke="#facbb7" strokeWidth=".75" key={i}>
          <path
            d={
              "M-20 " +
              (165 + i * 7) +
              " C 440 " +
              (-330 + i * 9) +
              " 850 " +
              (350 - i * 8) +
              " 1700 " +
              (75 + i * 4)
            }
          />
          <path
            d={
              "M-20 " +
              (630 + i * 7) +
              " C 440 " +
              (1050 - i * 12) +
              " 1030 " +
              (330 + i * 14) +
              " 1700 " +
              (810 - i * 7)
            }
          />
        </g>
      ))}
    </motion.svg>
  );
}
function Story({ c, open }) {
  const ref = useRef(),
    [step, S] = useState(0);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start start", "end end"],
  });
  useMotionValueEvent(scrollYProgress, "change", (v) =>
    S(Math.max(0, Math.min(2, Math.floor(v * 3)))),
  );
  const reduce = useMotionPreference();
  const { scrollYProgress: enter } = useScroll({
    target: ref,
    offset: ["start end", "start start"],
  });
  const travel = useSpring(enter, { stiffness: 130, damping: 27 });
  const turn = useTransform(travel, [0, 1], [16, 0]),
    zoom = useTransform(travel, [0, 1], [0.78, 1]),
    lift = useTransform(travel, [0, 1], [150, 0]);
  const go = (i) => {
    let el = ref.current;
    window.scrollTo({
      top:
        window.scrollY +
        el.getBoundingClientRect().top +
        (el.offsetHeight - innerHeight) * [0.245, 0.583, 0.95][i],
      behavior: reduce ? "instant" : "smooth",
    });
  };
  return (
    <section className="scrollarea" ref={ref}>
      <div className="sticky">
        <Lines progress={scrollYProgress} reduce={reduce} />
        <div className="story wrapper">
          <div className="chapter">
            <div className="overline">
              <Mouse size={16} /> Network storyboard
            </div>
            <AnimatePresence mode="wait">
              <motion.div
                key={step}
                initial={{ y: reduce ? 0 : 28, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                exit={{ opacity: 0, y: reduce ? 0 : -18 }}
                transition={{ duration: 0.33, ease }}
              >
                <h2>
                  {["The split", "The hop", "The merge"][step]}
                  <em>.</em>
                </h2>
                <p>
                  {
                    [
                      c.nodes[0].id +
                        " sent " +
                        money(c.amount) +
                        " to three accounts in " +
                        ([26, 52, 78][cases.indexOf(c)] || 45) +
                        " seconds. The largest transfer was " +
                        money((c.nodes[1] || c.nodes[0]).amount) +
                        ".",
                      "Each account passed on the full amount to a different recipient. The three branches stayed separate.",
                      "All three branches reached " +
                        (c.nodes[7] || c.nodes[c.nodes.length - 1]).id +
                        " within " +
                        c.duration +
                        ". This pattern warrants review by an investigator.",
                    ][step]
                  }
                </p>
              </motion.div>
            </AnimatePresence>
            <div className="steps">
              {["Split", "Hop", "Merge"].map((x, i) => (
                <button
                  key={x}
                  className={step === i ? "current" : ""}
                  onClick={() => go(i)}
                >
                  {x}
                </button>
              ))}
            </div>
          </div>
          <motion.div
            style={reduce ? {} : { rotateX: turn, scale: zoom, y: lift }}
            className="board"
          >
            <Graph
              c={c}
              story
              labels={false}
              scroll={scrollYProgress}
              follow
              stage={step + 1}
            />
            <div className="scrub">
              <motion.i style={{ scaleX: scrollYProgress }} />
            </div>
            <div className="proof">
              {c.txns.slice(step * 3, step * 3 + 3).map((t, i) => (
                <motion.button
                  key={t.id}
                  initial={{ opacity: 0, x: 18 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.07 }}
                  onClick={() => open(t)}
                >
                  <span>{t.time}</span>
                  {t.from.id}
                  <ChevronRight size={14} />
                  {t.to.id}
                  <b>{money(t.amount)}</b>
                </motion.button>
              ))}
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
function Modal({ close, children, wide, studio, title }) {
  const ref = useRef();
  useEffect(() => {
    let d = ref.current;
    d.showModal();
    d.querySelector(".palette input")?.focus();
    return () => d.close();
  }, []);
  return (
    <motion.dialog
      ref={ref}
      aria-label={title}
      className={studio ? "studio-dialog" : wide ? "wide" : ""}
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.26, ease }}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div>{children}</div>
    </motion.dialog>
  );
}
function saved(k, d) {
  try {
    return JSON.parse(localStorage.getItem(k)) ?? d;
  } catch {
    return d;
  }
}
function save(k, v) {
  try {
    localStorage.setItem(k, JSON.stringify(v));
  } catch {}
}
function App() {
  const [prefs, P] = useState(() => ({
    ...defaults,
    ...saved("mtSettings", {}),
  }));
  const systemReduce = useReducedMotion(),
    reduce = systemReduce || !prefs.motion;
  const patch = (values) => {
    const next = { ...prefs, ...values };
    P(next);
    save("mtSettings", next);
  };
  const [splash, B] = useState(() => !reduce && prefs.intro);
  const finish = () => {
    patch({ intro: false });
    B(false);
  };
  const [page, Page] = useState(locationPage),
    [dataset, SetData] = useState(null),
    [status, St] = useState(() => saved("mtReviews", {}));
  const update = (item, value) => {
    const next = { ...status, [item.id]: value };
    edits.apply({
      key: "mtReviews",
      before: status,
      after: next,
      id: item.id,
      label: item.id + " · " + value,
    });
  };
  React.useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = prefs.theme;
    root.dataset.motion = reduce ? "off" : "on";
    document.querySelector('meta[name="theme-color"]').content =
      prefs.theme === "night" ? "#21101b" : "#f5f0e6";
  }, [prefs.theme, reduce]);
  useEffect(() => {
    document.title = "MuleTrace India · " + page;
  }, [page]);
  const [dark, night] = useState(false),
    [links, setLinks] = useState(false),
    [node, N] = useState(null),
    [flags, G] = useState(() => saved("mtFlags", [])),
    [history, H] = useState(() => saved("mtLog", [])),
    [toast, J] = useState(""),
    [returnTo, D] = useState(null);
  const timer = useRef();
  const notify = (msg) => {
    clearTimeout(timer.current);
    J(msg);
    timer.current = setTimeout(() => J(""), 2200);
  };
  const log = (text, id = c.id) => {
    H((old) => {
      let next = [{ text, id, time: Date.now() }, ...old].slice(0, 100);
      save("mtLog", next);
      return next;
    });
  };
  const edits = useEdits({ St, G, log, notify });
  const toggle = (x) => {
    const yes = flags.includes(x.id);
    let f = yes ? flags.filter((id) => id !== x.id) : [...flags, x.id];
    edits.apply({
      key: "mtFlags",
      before: flags,
      after: f,
      id: c.id,
      label: x.id + (yes ? " flag removed" : " flagged for review"),
    });
  };
  const inspect = (x) => {
    N(x);
    if (x) log("Inspected " + x.id);
  };
  const dump = () => {
    exportCase(c);
    M(null);
    notify("Evidence CSV exported");
    log("Exported evidence CSV");
  };

  const [c, C] = useState(locationCase),
    [liveTick, setLiveTick] = useState(0),
    [apiError, setApiError] = useState(""),
    [modal, M] = useState(null),
    [type, T] = useState("All"),
    [vertical, V] = useState(innerWidth < 740),
    [full, F] = useState(false),
    [read, R] = useState(() => saved("mtRead", false));
  const applyLiveCases = (live) => {
    if (Array.isArray(live) && live.length) {
      cases.splice(0, cases.length, ...live);
      setLiveTick((n) => n + 1);
      C((cur) => live.find((x) => x.id === cur?.id) || live[0]);
    }
  };
  useEffect(() => {
    fetchBackendCases().then((res) => {
      if (!res?.ok) {
        setApiError(res?.error || "Backend unavailable.");
        return;
      }
      setApiError("");
      applyLiveCases(res.cases);
    });
  }, []);
  const { scrollYProgress } = useScroll(),
    progress = useSpring(scrollYProgress, { stiffness: 170, damping: 30 });
  const navigate = (target, item = c, push = true) => {
    if (
      !reduce &&
      document.startViewTransition &&
      target !== page &&
      !modal &&
      !full &&
      !node &&
      !splash
    ) {
      document.startViewTransition(() =>
        flushSync(() => changePage(target, item, push)),
      );
    } else changePage(target, item, push);
  };
  const changePage = (target, item, push) => {
    M(null);
    D(null);
    F(false);
    night(false);
    N(null);
    setLinks(false);
    Page(target);
    C(item);
    T("All");
    window.dispatchEvent(new Event("mt-network"));
    const hash =
      "#" +
      slug(target) +
      (["Money trail", "Network intelligence", "Evidence vault"].includes(
        target,
      )
        ? "/" + item.id
        : "");
    if (push && location.hash !== hash)
      window.history.pushState(null, "", hash);
    window.scrollTo({ top: 0, behavior: "instant" });
  };
  const open = (x) => {
      if (routes.includes(x)) {
        navigate(x);
        return;
      }
      if (x?.role || x === "Focus mode") {
        changePage("Money trail", c, true);
        if (x?.role) {
          inspect(x);
          requestAnimationFrame(() =>
            document
              .querySelector(".map")
              ?.scrollIntoView({ block: "center", behavior: "instant" }),
          );
        } else {
          F(true);
          night(true);
        }
        return;
      }
      if (x?.from) {
        D(
          typeof modal === "string" && modal !== "Search" && modal !== "Replay"
            ? modal
            : null,
        );
        log("Viewed " + x.id);
      } else D(null);
      if (x === "Case Autopilot") log("Prepared case report");
      M(x);
    },
    close = () => M(null);
  const choose = (x, action) => {
    // Keep the selected case and any associated dialog in a single render.
    if (action) changePage("Money trail", x, true);
    else navigate("Money trail", x);
    log("Opened case", x.id);
    if (action?.role) {
      N(action);
      log("Inspected " + action.id, x.id);
    } else if (action) {
      M(action);
      if (action?.from) log("Viewed " + action.id, x.id);
    }
  };
  useEffect(() => {
    const back = () => navigate(locationPage(), locationCase(), false);
    window.addEventListener("hashchange", back);
    return () => window.removeEventListener("hashchange", back);
  }, [page, c, reduce, modal, full, node, splash]);
  useEffect(() => {
    const resize = () => V(innerWidth < 740);
    const key = (e) => {
      if (e.key === "Escape" && !modal) {
        if (node) N(null);
        else {
          F(false);
          night(false);
        }
      }
      if (
        (e.metaKey || e.ctrlKey) &&
        e.key === "k" &&
        !splash &&
        modal !== "Guided demo"
      ) {
        e.preventDefault();
        open("Search");
      }
    };
    addEventListener("resize", resize);
    addEventListener("keydown", key);

    return () => {
      removeEventListener("resize", resize);
      removeEventListener("keydown", key);
    };
  }, [modal, node, page, c]);
  useEffect(() => {
    document.body.style.overflow =
      modal || full || splash || (node && vertical) ? "hidden" : "";
  }, [modal, full, splash, node, vertical]);
  const isNode = !!modal?.role,
    isTxn = !!modal?.from;
  useEffect(() => {
    if (reduce) return;
    let active;
    const reset = () => {
      active?.style.removeProperty("--bx");
      active?.style.removeProperty("--by");
      active = null;
    };
    const move = (e) => {
      const el = e.target.closest?.("button.solid,button.outline");
      if (active !== el) reset();
      if (!el || e.pointerType !== "mouse") return;
      active = el;
      let r = el.getBoundingClientRect();
      el.style.setProperty(
        "--bx",
        (e.clientX - r.left - r.width / 2) * 0.067 + "px",
      );
      el.style.setProperty(
        "--by",
        (e.clientY - r.top - r.height / 2) * 0.12 + "px",
      );
    };
    document.addEventListener("pointermove", move);
    return () => {
      reset();
      document.removeEventListener("pointermove", move);
    };
  }, [reduce]);
  const shared = {
    prefs,
    patch,
    notify,
    open,
    choose,
    c,
    flags,
    history,
    status,
    update,
    close,
    vertical,
  };
  return (
    <Edits.Provider value={edits}>
      <MotionPreference.Provider value={reduce}>
        <MotionConfig reducedMotion={reduce ? "always" : "never"}>
          <MotionLayer
            key={c.id + String(splash)}
            page={page}
            reduce={reduce}
            lock={!!(modal || splash || full || (node && vertical))}
          />
          <a
            inert={full || splash}
            className="skip4"
            href="#top"
            onClick={(e) => {
              e.preventDefault();
              document.getElementById("top").focus();
            }}
          >
            Skip to content
          </a>
          <header>
            <div className="wrapper topbar" inert={full || splash}>
              <Logo />
              <nav>
                {[LayoutGrid, FolderOpen, GitBranch, Files].map((I, i) => {
                  const name = routes[i],
                    active = page === name && modal !== "Tools";
                  return (
                    <button
                      key={name}
                      className={active ? "selected" : ""}
                      onClick={() => open(name)}
                      aria-current={active ? "page" : undefined}
                    >
                      <I />
                      {["Overview", "Cases", "Money trail", "Evidence"][i]}
                      {active && <motion.i layoutId="nav" />}
                    </button>
                  );
                })}
                <button
                  onClick={() => open("Tools")}
                  className={modal === "Tools" ? "selected" : ""}
                >
                  <Microscope />
                  Tools
                </button>
              </nav>
              <div className="actions">
                <IconBtn
                  className="command"
                  title="Search (Ctrl or ⌘ K)"
                  onClick={() => open("Search")}
                >
                  <Search />
                  <kbd>⌘ K</kbd>
                </IconBtn>
                <IconBtn
                  title={prefs.theme === "night" ? "Light theme" : "Dark theme"}
                  onClick={() =>
                    patch({
                      theme: prefs.theme === "night" ? "light" : "night",
                    })
                  }
                >
                  <motion.span
                    className="flex"
                    key={prefs.theme}
                    initial={{ rotate: -54, scale: 0.5 }}
                    animate={{ rotate: 0, scale: 1 }}
                  >
                    {prefs.theme === "night" ? <Sun /> : <Moon />}
                  </motion.span>
                </IconBtn>
                <IconBtn
                  title="Notifications"
                  className={read || !prefs.alerts ? "" : "unread"}
                  onClick={() => {
                    open("Notifications");
                    R(true);
                    save("mtRead", true);
                  }}
                >
                  <Bell />
                </IconBtn>
                <i />
                <IconBtn
                  className="avatar"
                  title="Analyst profile"
                  onClick={() => open("Profile")}
                >
                  {prefs.name
                    .split(/ +/)
                    .slice(0, 2)
                    .map((p) => p[0])
                    .join("")
                    .toUpperCase()}
                </IconBtn>
              </div>
            </div>
            <motion.div className="progress" style={{ scaleX: progress }} />
          </header>
          <AnimatePresence>
            {splash && <Intro finish={finish} />}
          </AnimatePresence>
          <AnimatePresence>
            {toast && (
              <motion.div
                role="status"
                className="toast"
                {...rise}
                exit={{ opacity: 0, y: 10 }}
              >
                <Check /> {toast}
                {(toast === edits.undo?.label ||
                  toast === "Redid · " + edits.undo?.label) && (
                  <button onClick={() => edits.run("undo")}>
                    <Undo2 />
                    Undo
                  </button>
                )}
                {toast === "Undid · " + edits.redo?.label && (
                  <button onClick={() => edits.run("redo")}>
                    <Redo2 />
                    Redo
                  </button>
                )}
              </motion.div>
            )}
          </AnimatePresence>
          <main id="top" tabIndex={-1} inert={splash}>
            <motion.div
              key={page + (page === "Overview" ? "" : c.id) + String(splash)}
              initial={{ opacity: reduce ? 1 : 0.12 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.34, ease }}
              className="stage3"
            >
              {page === "Overview" && (
                <Overview {...shared} selectCase={(item) => {
                  C(item);
                  T("All");
                }} />
              )}
              {page === "Cases" && <Explorer {...shared} />}
              {page === "Rescue" && <RescueView notify={notify} />}
              {page === "Sandbox" && <SandboxView />}
              {page === "Security" && <SecurityView notify={notify} />}
              {page === "Import data" && (
                <Importer
                  dataset={dataset}
                  setDataset={SetData}
                  onBackendSync={applyLiveCases}
                />
              )}
              {page === "Network intelligence" && (
                <div className="wrapper hub">
                  <div className="between pageTitle">
                    <h1>Network intelligence</h1>
                    <div className="flex items-center gap-3">
                      <button className="case" onClick={() => open("Cases")}>
                        {c.id}
                        <ChevronDown />
                      </button>
                      <button
                        className="solid"
                        onClick={() => open("Money trail")}
                      >
                        <GitBranch />
                        Money trail
                      </button>
                    </div>
                  </div>
                  <React.Suspense fallback={<Loading />}>
                    <Explore c={c} open={open} theme={prefs.theme} />
                  </React.Suspense>
                  <div className="under">
                    <span>Shared device · {c.device}</span>
                    <span>Beneficiary · {c.beneficiary}</span>
                  </div>
                </div>
              )}
              {page === "Money trail" && (
                <>
                  <div className="wrapper intro">
                    <motion.div className="title between" {...rise}>
                      <div className="name">
                        <h1>Money trail</h1>
                        <button className="case" onClick={() => open("Cases")}>
                          {c.id}
                          <ChevronDown size={16} />
                        </button>
                      </div>
                      <div className="tools">
                        <button
                          className="outline present4"
                          title="Guided demo"
                          aria-label="Guided demo"
                          onClick={() => open("Guided demo")}
                        >
                          <Presentation />
                        </button>
                        <button
                          className="outline"
                          onClick={() => open("Network intelligence")}
                        >
                          <Network />
                          Explore network
                        </button>
                        <button
                          className="outline autopilot"
                          onClick={() => open("Case Autopilot")}
                        >
                          <Sparkles />
                          Case Autopilot
                        </button>
                        <button
                          className="solid"
                          onClick={() => open("Replay")}
                        >
                          <Play fill="currentColor" />
                          Replay trail
                        </button>
                      </div>
                    </motion.div>
                    <Stats key={c.id + String(splash)} c={c} />
                    <MapView
                      key={"map" + c.id + String(splash)}
                      {...{
                        c,
                        vertical,
                        open,
                        full,
                        setFull: F,
                        log,
                        dark,
                        night,
                        links,
                        setLinks,
                        node,
                        inspect,
                        flags,
                        toggle,
                      }}
                    />
                    <div className="under">
                      <span>
                        <Clock3 size={15} />
                        {c.date} · {c.time} IST
                      </span>
                      <span>
                        9 transfers &nbsp; / &nbsp; {c.duration} &nbsp; / &nbsp;
                        Synthetic data
                      </span>
                    </div>
                  </div>
                </>
              )}
              {["Overview", "Money trail"].includes(page) && (
                <React.Fragment key={c.id}>
                  <Story c={c} open={open} />
                  <Toolbox c={c} open={open} />
                </React.Fragment>
              )}
              {["Overview", "Money trail", "Evidence vault"].includes(page) && (
                <>
                  <section id="evidence" className="wrapper evidence">
                    <div className="between">
                      <div>
                        <div className="overline">
                          {c.id} &nbsp; / &nbsp; {c.date}
                        </div>
                        {page === "Evidence vault" ? (
                          <h1>Evidence vault</h1>
                        ) : (
                          <h2>Evidence vault</h2>
                        )}
                      </div>
                      <div className="flex items-center gap-3 flex-wrap">
                        <Status {...{ c, status, update }} />
                        <button className="outline" onClick={dump}>
                          <Download />
                          Export CSV
                        </button>
                        <button
                          className="solid"
                          onClick={() => open("Case Autopilot")}
                        >
                          <Sparkles />
                          Case Autopilot
                        </button>
                      </div>
                    </div>
                    <div className="steps">
                      {["All", "Split", "Hop", "Merge"].map((t) => (
                        <button
                          aria-pressed={type === t}
                          className={type === t ? "current" : ""}
                          key={t}
                          onClick={() => T(t)}
                        >
                          {t}
                        </button>
                      ))}
                    </div>
                    <Rows
                      rows={c.txns.filter(
                        (t) => type === "All" || t.stage === type,
                      )}
                      open={open}
                    />
                  </section>
                </>
              )}
              <footer className="wrapper foot3">
                <Logo />
                <span>Synthetic workspace · For human review</span>
                <UndoBar />
                <button onClick={() => open("Settings")}>
                  <Settings />
                  Settings
                </button>
              </footer>
            </motion.div>
          </main>
          {modal && (
            <Modal
              key={modal.id || modal}
              title={modal.id || modal}
              studio={modal === "Guided demo"}
              close={close}
              wide={modal === "Replay" || modal === "Tools"}
            >
              {modal === "Guided demo" ? (
                <React.Suspense fallback={<Loading />}>
                  <Studio {...{ c, vertical, close, open }} />
                </React.Suspense>
              ) : modal === "Replay" ? (
                <Replay {...{ c, vertical, open, close }} />
              ) : (
                <div className="box" data-lenis-prevent>
                  <div className="between">
                    <h2>
                      {modal.id ||
                        { Cases: "Case explorer", Search: "Command palette" }[
                          modal
                        ] ||
                        modal}
                    </h2>
                    <IconBtn title="Close" onClick={close}>
                      <X />
                    </IconBtn>
                  </div>
                  {modal === "Tools" && (
                    <div className="toolmenu">
                      {[
                        [
                          "Guided demo",
                          Presentation,
                          "Present the investigation in five steps",
                        ],
                        [
                          "Customize overview",
                          LayoutDashboard,
                          "Choose dashboard widgets",
                        ],
                        ...toolsList,
                        ["Import data", Upload, "Preview CSV or JSON"],
                        ["Settings", Settings, "Theme and preferences"],
                        [
                          "Onboarding",
                          Lightbulb,
                          "Tour the investigator workspace",
                        ],
                        ["Sign in", LogIn, "Local demo profile"],
                        [
                          "Network intelligence",
                          Network,
                          "Inspect shared links",
                        ],
                        ["Focus mode", Moon, "Open the dark network view"],
                        ["Replay", Play, "Replay the money trail"],
                        ["Evidence vault", Files, "Inspect source records"],
                      ].map(([name, I, detail]) => (
                        <button
                          key={name}
                          className="item"
                          onClick={() => open(name)}
                        >
                          <I />
                          <span>
                            {name}
                            <small>{detail}</small>
                          </span>
                          <ChevronRight />
                        </button>
                      ))}
                    </div>
                  )}
                  {toolsList.some(([name]) => modal === name) && (
                    <ToolView name={modal} {...{ c, open, log, history }} />
                  )}
                  {modal === "Search" && (
                    <Palette {...{ open, choose, c, dump }} />
                  )}
                  {modal === "Notifications" && <Alerts {...shared} />}
                  {modal === "Customize overview" && (
                    <LayoutOptions {...shared} />
                  )}
                  {modal === "Settings" && <Preferences {...shared} />}
                  {["Sign in", "Onboarding"].includes(modal) && (
                    <Welcome login={modal === "Sign in"} {...shared} />
                  )}
                  {modal === "Profile" && (
                    <div className="profile3">
                      <div className="access3">
                        <UserRound />
                        <h3>{prefs.name}</h3>
                        <span>{prefs.role} · Team DJDA</span>
                      </div>
                      {[
                        [Settings, "Settings"],
                        [Lightbulb, "Onboarding"],
                        [LogIn, "Sign in"],
                      ].map(([Icon, name]) => (
                        <button
                          className="item"
                          key={name}
                          onClick={() => open(name)}
                        >
                          <Icon />
                          <span>
                            {name === "Sign in" ? "Switch demo profile" : name}
                          </span>
                          <ChevronRight />
                        </button>
                      ))}
                      <button
                        className="item"
                        onClick={() => {
                          close();
                          B(true);
                        }}
                      >
                        <Play />
                        <span>Replay introduction</span>
                      </button>
                      <p>
                        Local demo with synthetic transfers and illustrative
                        scores.
                      </p>
                    </div>
                  )}
                  {isTxn && (
                    <>
                      <p>
                        {c.date} · {modal.time} IST · {modal.stage}
                      </p>
                      <h2>{money(modal.amount)}</h2>
                      {[modal.from, modal.to].map((x, i) => (
                        <button
                          key={i}
                          className="item"
                          onClick={() => open(x)}
                        >
                          <UserRound />
                          <span>
                            {x.id}
                            <small>{i ? "Receiver" : "Sender"}</small>
                          </span>
                          <ChevronRight />
                        </button>
                      ))}
                    </>
                  )}
                  {returnTo && isTxn && (
                    <button
                      className="outline"
                      style={{ display: "flex", margin: "14px 0" }}
                      onClick={() => open(returnTo)}
                    >
                      Back to {returnTo}
                    </button>
                  )}
                  {(isNode || isTxn) && (
                    <button className="link" onClick={() => open("Search")}>
                      Browse case records
                    </button>
                  )}
                </div>
              )}
            </Modal>
          )}
        </MotionConfig>
      </MotionPreference.Provider>
    </Edits.Provider>
  );
}
class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { err: null };
  }
  static getDerivedStateFromError(err) {
    return { err };
  }
  render() {
    if (this.state.err) {
      return (
        <pre style={{ padding: 24, color: "#7c213f", whiteSpace: "pre-wrap" }}>
          {String(this.state.err?.stack || this.state.err)}
        </pre>
      );
    }
    return this.props.children;
  }
}
createRoot(document.getElementById("root")).render(
  <ErrorBoundary>
    <MotionConfig reducedMotion="user">
      <App />
    </MotionConfig>
  </ErrorBoundary>,
);
