import { desktop, mobile, stream } from "./Graph";
import { Edits } from "./Actions";
import { useMotionPreference } from "./motionPreference";
import React, { lazy, Suspense, useState, useEffect, useRef } from "react";
import { motion } from "framer-motion";
import {
  Sun,
  Moon,
  Upload,
  UserRound,
  ShieldCheck,
  Check,
  ScanLine,
  ChevronRight,
  LogOut,
  Mail,
  ArrowLeft,
  Layers,
  FileDown,
  RotateCw,
  Download,
  Settings,
  PenLine,
  Lightbulb,
  Activity,
  Network,
  Monitor,
  Flag,
  Bell,
  Clock3,
  LogIn,
} from "lucide-react";
import { cases, money } from "./data";
import { createPDF, graphSvg, saveFile } from "./exports";
import { Loading } from "./Workspace";
const Charts = lazy(() => import("./Charts")),
  Sculpture = lazy(() => import("./Sculpture"));
export const defaults = {
  name: "Demo Analyst",
  role: "Investigator",
  theme: "light",
  motion: true,
  alerts: true,
  intro: true,
  profile: true,
};
export function Preferences({ prefs, patch, open, notify, close }) {
  const [name, N] = useState(prefs.name),
    [role, R] = useState(prefs.role);
  return (
    <div className="preferences">
      <div className="overline">Investigator profile</div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!name.trim()) return;
          patch({ name: name.trim(), role });
          close();
          notify("Profile updated");
        }}
      >
        <label>
          Display name
          <input
            value={name}
            maxLength={38}
            required
            onChange={(e) => N(e.target.value)}
          />
        </label>
        <label>
          Demo role
          <select value={role} onChange={(e) => R(e.target.value)}>
            <option>Investigator</option>
            <option>Lead analyst</option>
            <option>Reviewer</option>
          </select>
        </label>
        <button className="solid" disabled={!name.trim()}>
          Save profile
        </button>
      </form>
      <div className="overline">Appearance and preferences</div>
      {[
        [Moon, "Night theme", "theme"],
        [Activity, "Animation and smooth scrolling", "motion"],
        [Bell, "Activity notifications", "alerts"],
        [Monitor, "Show intro on next visit", "intro"],
      ].map(([I, t, k]) => {
        const value = k === "theme" ? prefs.theme === "night" : prefs[k];
        return (
          <button
            className="item switch3"
            key={k}
            role="switch"
            aria-checked={value}
            onClick={() =>
              patch({
                [k]: k === "theme" ? (value ? "light" : "night") : !value,
              })
            }
          >
            <I />
            <span>{t}</span>
            <i />
          </button>
        );
      })}
      <button className="item" onClick={() => open("Onboarding")}>
        <Lightbulb />
        <span>Workspace walkthrough</span>
        <ChevronRight />
      </button>
      <button className="item" onClick={() => open("Sign in")}>
        <LogOut />
        <span>Switch demo profile</span>
        <ChevronRight />
      </button>
      <p>Demo profiles, notes and preferences are stored in this browser.</p>
    </div>
  );
}
export function Welcome({ prefs, patch, open, close, login }) {
  const [name, N] = useState(prefs.name),
    [step, S] = useState(0);
  const cards = [
    [
      "Find a case",
      "Select a priority case on the overview to preview the money trail. Choose Investigate case to see the full record.",
      ScanLine,
    ],
    [
      "Follow the money",
      "Play the nine transfers in order. Open Network intelligence to unfold branches and inspect shared devices.",
      Network,
    ],
    [
      "Check the evidence",
      "Select an account to add a note. Case Autopilot links every stage to its source transfers and exports a PDF.",
      ShieldCheck,
    ],
  ];
  const [title, detail, Icon] = cards[step];
  return login ? (
    <form
      className="welcome3"
      onSubmit={(e) => {
        e.preventDefault();
        if (name.trim()) {
          patch({ name: name.trim(), profile: true });
          open("Onboarding");
        }
      }}
    >
      <div className="access3">
        <UserRound />
        <h3>Investigator access</h3>
        <span>Local demo · No credentials required</span>
      </div>
      <label>
        Display name
        <input
          placeholder="Your name"
          maxLength={38}
          value={name}
          onChange={(e) => N(e.target.value)}
          required
        />
      </label>
      <button disabled={!name.trim()} className="solid">
        <LogIn />
        Enter demo workspace
      </button>
      <p>
        This is a frontend sign-in preview. Changing the profile keeps the same
        local case data.
      </p>
    </form>
  ) : (
    <div className="walkthrough">
      <motion.div
        className="access3"
        key={step}
        initial={{ opacity: 0.2, x: 10 }}
        animate={{ opacity: 1, x: 0 }}
      >
        <Icon />
        <h3>{title}</h3>
        <span>{step + 1} / 3</span>
      </motion.div>
      <p>{detail}</p>
      <div className="between">
        <button onClick={() => (step ? S(step - 1) : close())}>
          {step ? "Back" : "Skip tour"}
        </button>
        <button
          className="solid"
          onClick={() => (step === 2 ? open("Overview") : S(step + 1))}
        >
          {step === 2 ? "Open overview" : "Next"}
        </button>
      </div>
    </div>
  );
}
export function Review({ node, c, log, open }) {
  const edits = React.useContext(Edits);
  const key = "mtNotes:" + c.id + ":" + node.id;
  const [text, T] = useState(() => {
      try {
        return localStorage.getItem(key) || "";
      } catch {
        return "";
      }
    }),
    [saved, S] = useState("");
  useEffect(() => {
    const changed = (e) => {
      if (e.detail.key === key) {
        T(e.detail.value);
        S("Saved locally");
      }
    };
    window.addEventListener("mt-note", changed);
    return () => window.removeEventListener("mt-note", changed);
  }, [key]);
  return (
    <div className="review">
      <Suspense fallback={<Loading />}>
        <Charts node={node} />
      </Suspense>
      <h4>Transaction history</h4>
      {node.related.map((t) => (
        <button className="between txline" key={t.id} onClick={() => open(t)}>
          <small>{t.time}</small>
          {t.to === node ? "In" : "Out"}
          <b>{money(t.amount)}</b>
        </button>
      ))}
      <h4>
        <label htmlFor="note">Investigator notes</label>
      </h4>
      <textarea
        id="note"
        rows="3"
        maxLength={1000}
        placeholder="Add a note for this account"
        value={text}
        onChange={(e) => {
          T(e.target.value);
          S("");
        }}
      />
      <div className="between">
        <button
          className="link"
          onClick={() => {
            try {
              const before = localStorage.getItem(key) || "";
              if (before === text) S("No changes");
              else if (
                !edits.apply({
                  key,
                  before,
                  after: text,
                  id: c.id,
                  label: "Note for " + node.id,
                })
              )
                S("Storage unavailable");
            } catch {
              S("Storage unavailable");
            }
          }}
        >
          <PenLine />
          Save note
        </button>
        <small role="status">{saved}</small>
      </div>
    </div>
  );
}
export function ExplainFactors({ factors }) {
  const [active, A] = useState(0);
  return (
    <div className="shap3">
      {factors.map(([name, n], i) => (
        <button
          className={i === active ? "active" : ""}
          aria-pressed={i === active}
          onClick={() => A(i)}
          key={name}
        >
          <span>{name}</span>+{n} pts
          <motion.i
            initial={{ scaleX: 0 }}
            animate={{ scaleX: 1 }}
            style={{ width: (100 * n) / factors[0][1] + "%" }}
          />
        </button>
      ))}
      <p>
        {
          [
            "Compares the case day with the account’s own 30-day average.",
            "Measures how quickly funds move across the observed paths.",
            "Accounts for shared infrastructure and repeated destinations.",
          ][active]
        }
      </p>
    </div>
  );
}
export function Comparison({ c, Print }) {
  const others = cases.filter((x) => x !== c);
  const [x, X] = useState(others[0]),
    [d3, D] = useState(false);
  const ok = useMotionPreference(),
    available = React.useMemo(
      () => !ok && !!document.createElement("canvas").getContext("webgl2"),
      [ok],
    );
  const stats = [
    ["Branches", 3, 3],
    ["Shared device users", c.shared.length, x.shared.length],
    [
      "Duration (seconds)",
      168 * (cases.indexOf(c) + 1),
      168 * (cases.indexOf(x) + 1),
    ],
  ];
  const mean =
    stats.reduce((a, [, b, d]) => a + Math.min(b, d) / Math.max(b, d), 0) / 3;
  return (
    <div className="comparison">
      {!ok && (
        <button className="outline" onClick={() => D(!d3)}>
          <RotateCw />
          {d3 ? "Hide 3D view" : "Explore in 3D"}
        </button>
      )}
      {d3 && (
        <div className="volume">
          <Suspense fallback={<Loading />}>
            {available ? <Sculpture c={c} /> : <WireModel c={c} />}
          </Suspense>
        </div>
      )}
      <div className="between">
        <h4>Compare rings</h4>
        <select
          aria-label="Compare case"
          value={x.id}
          onChange={(e) => X(others.find((t) => t.id === e.target.value))}
        >
          {others.map((t) => (
            <option key={t.id}>{t.id}</option>
          ))}
        </select>
      </div>
      <div className="twins">
        {[c, x].map((t) => (
          <div key={t.id}>
            <Print c={t} />
            {t.id}
          </div>
        ))}
      </div>
      <div className="bars">
        {stats.map(([l, a, b]) => (
          <div key={l}>
            <div className="between">
              <span>{l}</span>
              <b>
                {a} / {b}
              </b>
            </div>
            <div>
              <motion.div
                animate={{
                  width: (Math.min(a, b) / Math.max(a, b)) * 100 + "%",
                }}
              />
            </div>
          </div>
        ))}
      </div>
      <h3>{Math.round(mean * 100)}% similarity</h3>
      <small>
        Average of smaller-to-larger ratios across these three features. This
        comparison does not establish common ownership.
      </small>
    </div>
  );
}
export function ReportButtons({ c, log, open }) {
  const [busy, B] = useState(false),
    [err, E] = useState(false);
  return (
    <div className="reportactions">
      <button
        className="solid"
        disabled={busy}
        onClick={async () => {
          B(true);
          try {
            const doc = await createPDF(c);
            doc.save(c.id + "-report.pdf");
            log("Exported case PDF");
          } catch {
            E(true);
          } finally {
            B(false);
          }
        }}
      >
        <FileDown />
        {busy ? "Preparing…" : "Export PDF"}
      </button>
      <button
        className="outline"
        onClick={() => {
          saveFile(c.id + "-graph.svg", graphSvg(c), "image/svg+xml");
          log("Exported SVG graph");
        }}
      >
        <Network />
        Graph SVG
      </button>
      {err && (
        <p role="alert">
          The PDF could not be prepared. Retry or use the text export.
        </p>
      )}
    </div>
  );
}
export function Alerts({ choose, prefs, history, status, flags }) {
  const [filter, F] = useState("Cases");
  return (
    <div>
      <div className="steps">
        {["Cases", "Activity"].map((x) => (
          <button
            key={x}
            className={filter === x ? "current" : ""}
            onClick={() => F(x)}
          >
            {x}
          </button>
        ))}
      </div>
      {filter === "Cases" ? (
        <>
          {cases
            .filter((x) => status[x.id] !== "Reviewed" && x.risk >= 80)
            .map((x) => (
              <button key={x.id} className="item" onClick={() => choose(x)}>
                <Bell />
                <span>
                  {x.id} · {status[x.id] || "Needs review"}
                  <small>
                    {x.date} · Risk {x.risk}/100
                  </small>
                </span>
                <ChevronRight />
              </button>
            ))}
          {flags.map((id) => (
            <button
              key={id}
              className="item"
              onClick={() => {
                const c = cases.find((k) => k.nodes.some((n) => n.id === id));
                if (c)
                  choose(
                    c,
                    c.nodes.find((n) => n.id === id),
                  );
              }}
            >
              <Flag />
              <span>{id} flagged</span>
              <ChevronRight />
            </button>
          ))}
          {!flags.length &&
            cases
              .filter((x) => x.risk >= 80)
              .every((x) => status[x.id] === "Reviewed") && (
              <p>No high-risk cases awaiting review.</p>
            )}
        </>
      ) : (
        <>
          {history.slice(0, 10).map((e, i) => (
            <div key={i} className="event">
              <Clock3 />
              <span>
                {e.text}
                <small>{new Date(e.time).toLocaleString("en-IN")}</small>
              </span>
            </div>
          ))}
          {!history.length && <p>No recent activity.</p>}
        </>
      )}
    </div>
  );
}
export function WireModel({ c, morph = false, vertical = false }) {
  const reduced = useMotionPreference();
  const ref = useRef();
  useEffect(() => {
    const canvas = ref.current,
      ctx = canvas.getContext("2d");
    let id,
      last = 0,
      tilt = 0.25,
      rot = 0.5,
      theta = 0;
    const move = (e) => {
      let b = canvas.getBoundingClientRect();
      rot = ((e.clientX - b.left) / b.width - 0.5) * 2;
      tilt = ((e.clientY - b.top) / b.height - 0.5) * 2;
    };
    const pts = Array.from({ length: 54 }, (_, i) => {
      let t = i / 53,
        r = 0.39 + 1.22 * Math.sin(Math.PI * t) ** 0.65;
      return Array.from({ length: 121 }, (_, k) => {
        const a = (k * Math.PI) / 60,
          v =
            r *
            (1 +
              0.17 * Math.cos(3 * a + t * c.shared.length) +
              0.06 * Math.sin(6 * a + t * 2));
        return [
          Math.sin(a) * v,
          Math.cos(a) * v,
          (t - 0.5) * 2.1 + 0.2 * Math.sin(a * 3 + t * 5),
        ];
      });
    });
    const start = performance.now();
    const grid = vertical ? mobile : desktop;
    const starts =
      morph && !reduced
        ? pts.map((ring, i) => {
            const t = c.txns[Math.floor(i / 6)],
              path = document.createElementNS(
                "http://www.w3.org/2000/svg",
                "path",
              );
            path.setAttribute(
              "d",
              stream(
                grid[t.from.n],
                grid[t.to.n],
                ((i % 6) - 2.5) / 3,
                Math.floor(i / 6),
                vertical,
              ),
            );
            const len = path.getTotalLength();
            return ring.map((_, k) => {
              const p = path.getPointAtLength((k / 120) * len);
              return vertical
                ? [430 + (p.x - 200) * 0.82, 250 + (p.y - 306) * 0.8]
                : [430 + (p.x - 600) * 0.71, 250 + (p.y - 211) * 0.71];
            });
          })
        : null;
    function draw(now) {
      if (!reduced) id = requestAnimationFrame(draw);
      if (!reduced && (now - last < 33 || document.hidden)) return;
      last = now;
      theta += 0.006;
      let w = canvas.width,
        h = canvas.height,
        ax = Math.cos(tilt),
        ay = Math.sin(tilt),
        bx = Math.cos(rot),
        by = Math.sin(rot),
        co = Math.cos(theta),
        si = Math.sin(theta);
      ctx.clearRect(0, 0, w, h);
      pts.forEach((ring, i) => {
        ctx.beginPath();
        ctx.strokeStyle = i < 36 ? "#64e4cfad" : "#ffb497c2";
        ctx.lineWidth = i % 6 === 0 ? 2.5 : 1.2;
        const t = starts
          ? Math.min(1, Math.max(0, (now - start - i * 3) / 890))
          : 1;
        const blend = t * t * (3 - 2 * t);
        ring.forEach(([x, y, z], k) => {
          let a = co * x - si * y,
            b = si * x + co * y,
            m = a * bx + z * by,
            n = z * bx - a * by,
            f = (95 * 6) / (6 - b * ay - n * ax);
          const tx = w / 2 + m * f,
            ty = h / 2 + (b * ax - n * ay) * f;
          if (blend === 1) ctx.lineTo(tx, ty);
          else {
            const [sx, sy] = starts[i][k];
            ctx.lineTo(sx + (tx - sx) * blend, sy + (ty - sy) * blend);
          }
        });
        ctx.stroke();
      });
    }
    canvas.addEventListener("pointermove", move);
    id = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(id);
      canvas.removeEventListener("pointermove", move);
    };
  }, [c, vertical, reduced, morph]);
  return (
    <canvas
      ref={ref}
      width="860"
      height="500"
      aria-label="Rotating 3D ring model"
      style={{ objectFit: "contain" }}
    />
  );
}
