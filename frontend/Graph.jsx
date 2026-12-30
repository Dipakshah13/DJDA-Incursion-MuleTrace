import { useMotionPreference } from "./motionPreference";
import React, { useId } from "react";
import { motion, useMotionValue, useTransform } from "framer-motion";
import { Landmark, UserRound, Wallet } from "lucide-react";
import { money } from "./data";

export const desktop = [
  [140, 197],
  [423, 58],
  [362, 202],
  [458, 338],
  [769, 58],
  [828, 202],
  [740, 338],
  [1060, 197],
];
export const mobile = [
  [200, 67],
  [68, 220],
  [200, 220],
  [332, 220],
  [68, 373],
  [200, 373],
  [332, 373],
  [200, 526],
];
const hues = ["#534f49", "#008e86", "#80203d"];
const ease = [0.19, 1, 0.22, 1];
export function stream(start, end, v, k, vertical) {
  const [x, y] = vertical ? [start[1], start[0]] : start,
    [u, w] = vertical ? [end[1], end[0]] : end;
  const p = (a, b) => (vertical ? b + " " + a : a + " " + b);
  const length = u - x;
  let bend = [-13, 0, 11, -32, -19, -20, -8, 1, 11][k];
  if (vertical) bend = k === 4 ? 0 : ((k % 3) - 1) * 11;
  const size = vertical ? 19 : k === 4 ? 42 : 34;
  return (
    "M" +
    p(x, y) +
    " C" +
    p(x + length * (0.42 + v * 0.1), y + bend + v * size) +
    " " +
    p(
      u - length * (0.4 - v * 0.085),
      w + bend + v * size * (k % 3 === 1 ? 0.65 : -0.22),
    ) +
    " " +
    p(u, w)
  );
}
const Flow = React.memo(function Flow({
  a,
  b,
  k,
  vertical,
  prefix,
  muted,
  paused,
  speed,
  highlight,
  current,
  scroll,
}) {
  const reduced = useMotionPreference();
  const fallback = useMotionValue(1);
  const interval = Math.floor(k / 3) / 3;
  const pct = useTransform(
    scroll || fallback,
    [interval, interval + 0.235],
    [0.12, 1],
  );
  const reveal = useTransform(pct, (v) =>
    vertical
      ? "inset(0 0 " + (1 - v) * 100 + "% 0)"
      : "inset(0 " + (1 - v) * 100 + "% 0 0)",
  );
  const path = (v) => stream(a, b, v, k, vertical);
  const end = k >= 6;
  const color = end ? "url(#" + prefix + "link)" : "#009d93";
  return (
    <motion.g
      style={scroll && !reduced ? { clipPath: reveal } : undefined}
      initial={{ opacity: 0 }}
      animate={{ opacity: muted ? 0.09 : 1 }}
      transition={{ duration: 0.3 }}
    >
      {Array.from({ length: 27 }, (_, i) => (
        <path
          key={i}
          d={path((i - 13) / 13)}
          fill="none"
          stroke={color}
          strokeWidth={i % 5 === 0 ? 1.25 : 0.86}
          opacity={0.32 + 0.42 * Math.pow(Math.cos(i * 0.33), 2)}
        />
      ))}
      <motion.path
        d={path(0)}
        fill="none"
        stroke={color}
        strokeWidth="2"
        initial={{ pathLength: reduced ? 1 : 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 1.15, delay: k * 0.08, ease }}
      />
      {current && (
        <g>
          <path
            d={path(0)}
            stroke={end ? "#b93865" : "#02baa4"}
            strokeWidth="5"
            opacity=".72"
            fill="none"
          />
          {!paused && !reduced && (
            <g>
              <circle r="18" fill={end ? "#ff759c" : "#01fbd7"} opacity=".25" />
              <circle
                r="10"
                fill={end ? "#fa6389" : "#02b5a2"}
                stroke="#fffde8"
                strokeWidth="3"
              />
              <circle r="3" fill="white" />
              <animateMotion
                ref={(el) => {
                  if (el && !el.dataset.begun) {
                    el.dataset.begun = "1";
                    el.beginElement?.();
                  }
                }}
                path={path(0)}
                begin="indefinite"
                dur={1.1 / speed + "s"}
                fill="freeze"
                calcMode="spline"
                keyTimes="0;1"
                keyPoints="0;1"
                keySplines=".3 0 .4 1"
              />
            </g>
          )}
        </g>
      )}
      {!reduced &&
        !paused &&
        !current &&
        [0, 0.58, -0.64].map((v, i) => (
          <circle
            key={i}
            className="particle"
            r={i ? 2.8 : highlight ? 6 : 4.5}
            fill={end ? "#942448" : "#007e75"}
            stroke="#fff9e8"
            strokeWidth="1.1"
          >
            <animateMotion
              path={path(v)}
              dur={
                (2.45 + (k % 3) * 0.55 + i * 0.45) /
                  (speed * (highlight ? 1.35 : 1)) +
                "s"
              }
              begin={-k * 0.69 - i * 1.42 + "s"}
              repeatCount="indefinite"
            />
          </circle>
        ))}
    </motion.g>
  );
});
const Texture = React.memo(function Texture({ vertical, points }) {
  return (
    <g fill="none">
      {[0, 1].map((side) => {
        const c = side ? "#87314c" : "#457671";
        const [x, y] = points[side ? 7 : 0];
        return (
          <g
            key={side}
            transform={
              "translate(" +
              x +
              " " +
              y +
              ") rotate(" +
              (vertical ? (side ? 90 : -90) : side ? 0 : 180) +
              ")"
            }
          >
            {Array.from({ length: 53 }, (_, n) => {
              let q = n / 26 - 1,
                h = q * 320;
              return (
                <path
                  key={n}
                  d={"M0 0 C 113 " + q * 51 + " 88 " + h + " 345 " + h}
                  stroke={c}
                  opacity=".2"
                  strokeWidth=".9"
                />
              );
            })}
            {[-1, 1].map((d) => (
              <g
                key={d}
                transform={"scale(1 " + d + ")"}
                stroke={c}
                opacity=".45"
              >
                <path
                  d="M0 0 L66 101 L158 128 M66 101 L29 184 L-48 151 L0 0 M-48 151 L-122 200 M-48 151 L-166 115"
                  strokeDasharray="3 5"
                />
                {[
                  [66, 101],
                  [29, 184],
                  [-48, 151],
                  [-166, 115],
                ].map(([a, b], i) => (
                  <g key={i}>
                    <circle cx={a} cy={b} r="8" opacity=".5" />
                    <circle cx={a} cy={b} r="3.5" fill={c} />
                  </g>
                ))}
              </g>
            ))}
          </g>
        );
      })}
    </g>
  );
});
export default function Graph({
  c,
  vertical = false,
  select,
  stage = 3,
  labels = true,
  focus = -1,
  story = false,
  selected,
  links = false,
  paused = false,
  speed = 1,
  upto = 9,
  follow = false,
  camera = 0,
  tracking = true,
  scroll,
}) {
  const prefix = "s" + useId().replace(/[^a-zA-Z0-9]/g, "");
  const pts = vertical ? mobile : desktop;
  const [hover, H] = React.useState(null);
  const root = React.useRef();
  React.useEffect(() => {
    const svg = root.current;
    if (!window.IntersectionObserver || !svg.pauseAnimations) return;
    const watcher = new IntersectionObserver(([entry]) =>
      entry.isIntersecting ? svg.unpauseAnimations() : svg.pauseAnimations(),
    );
    watcher.observe(svg);
    return () => watcher.disconnect();
  }, []);
  const activeNode = hover ?? selected;
  const branch = activeNode > 0 && activeNode < 7 ? (activeNode - 1) % 3 : -1;
  const reduced = useMotionPreference();
  const target =
    selected != null
      ? pts[selected]
      : follow
        ? [0, 310, 600, 890][stage]
        : null;
  const track = tracking && camera > 0 && !reduced,
    returnWide = track && camera === 9;
  const scale = track
    ? vertical
      ? 1.08
      : 1.17
    : selected != null
      ? 1.085
      : follow
        ? 1.09
        : 1;
  const dest = pts[c.txns[camera - 1]?.to.n ?? 0];
  const origin = pts[c.txns[camera - 1]?.from.n ?? 0];
  const shot = (point, axis) =>
    Math.round(
      ((vertical ? [200, 306] : [600, 211])[axis] - point[axis]) *
        (vertical ? 0.09 : axis ? 0.28 : 0.2),
    );
  const pan = (axis) =>
    paused
      ? camera === 9
        ? 0
        : shot(dest, axis)
      : [
          shot(origin, axis),
          shot(dest, axis),
          camera === 9 ? 0 : shot(dest, axis),
        ];
  const offset = track
    ? [pan(0), pan(1)]
    : target && selected != null
      ? [
          (vertical ? 200 - target[0] : 600 - target[0]) * 0.055,
          (vertical ? 306 - target[1] : 211 - target[1]) * 0.055,
        ]
      : follow
        ? [(600 - target) * 0.105, 0]
        : [0, 0];

  const size = vertical ? "0 0 400 613" : "0 0 1200 422";
  return (
    <svg
      ref={root}
      className={"network " + (story ? "mini" : "")}
      viewBox={size}
      aria-label="Money moves from one source through three branches to a single destination"
    >
      <defs>
        <linearGradient
          id={prefix + "link"}
          x1="0%"
          y1="0%"
          x2={vertical ? "0%" : "100%"}
          y2={vertical ? "100%" : "0%"}
        >
          <stop stopColor="#009f93" />
          <stop offset="1" stopColor="#922447" />
        </linearGradient>
        {hues.map((h, i) => (
          <radialGradient key={h} id={prefix + i} cx=".32" cy=".16" r=".84">
            <stop stopColor={["#777469", "#27b9a7", "#b04162"][i]} />
            <stop offset="1" stopColor={h} />
          </radialGradient>
        ))}
      </defs>
      <motion.g
        initial={false}
        style={{ transformOrigin: "50% 50%", transformBox: "view-box" }}
        animate={{
          scale: reduced
            ? 1
            : returnWide
              ? paused
                ? 1
                : [scale, scale, 1]
              : scale,
          x: reduced ? 0 : offset[0],
          y: reduced ? 0 : offset[1],
        }}
        transition={
          track && !paused
            ? {
                duration: 1.28 / speed,
                ease: [0.32, 0.02, 0.42, 1],
                times: [0, 0.75, 1],
              }
            : { type: "spring", stiffness: 97, damping: 20 }
        }
      >
        {!story && <Texture points={pts} vertical={vertical} />}
        {c.txns.map(
          ({ from, to }, k) =>
            pts[from?.n] &&
            pts[to?.n] &&
            (focus < 0 || k % 3 === focus) &&
            k < upto &&
            stage > Math.floor(k / 3) && (
              <Flow
                key={k}
                a={pts[from.n]}
                b={pts[to.n]}
                k={k}
                vertical={vertical}
                prefix={prefix}
                scroll={scroll}
                current={camera === k + 1}
                muted={
                  (branch >= 0 && k % 3 !== branch) ||
                  (camera > 0 && camera < 9 && k + 1 !== camera)
                }
                highlight={branch >= 0 && k % 3 === branch}
                paused={paused || (camera > 0 && camera !== k + 1)}
                speed={speed}
              />
            ),
        )}
        {links &&
          [c.shared, [4, 5, 6]].map((group, g) => {
            const [x, y] = vertical
              ? g
                ? [314, 471]
                : [86, 127]
              : g
                ? [973, 83]
                : [227, 83];
            return (
              <motion.g
                key={g}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="shared"
              >
                {group.map((i) => (
                  <motion.path
                    key={i}
                    d={
                      "M" +
                      x +
                      " " +
                      y +
                      " Q" +
                      (vertical ? pts[i][0] : x) +
                      " " +
                      (vertical ? y : pts[i][1]) +
                      " " +
                      pts[i].join(" ")
                    }
                    fill="none"
                    strokeDasharray="5 5"
                    strokeWidth="1.8"
                  />
                ))}
                <rect x={x - 47} y={y - 22} width="94" height="44" rx="10" />
                <text x={x} y={y - 4}>
                  {g ? "Beneficiary" : "Device"}
                </text>
                <text x={x} y={y + 12}>
                  {g ? c.beneficiary : c.device}
                </text>
              </motion.g>
            );
          })}
        {c.nodes.map((node, n) => {
          const [x, y] = pts[n],
            kind = n === 0 ? 0 : n === 7 ? 2 : 1,
            main = kind !== 1,
            r = main ? (vertical ? 32 : 40) : vertical ? 22 : 24;
          const Icon = [Landmark, UserRound, Wallet][kind],
            icon = main ? r * 0.97 : 25,
            h = hues[kind];
          const active =
            (main ||
              ((focus < 0 || (n - 1) % 3 === focus) &&
                (branch < 0 || (n - 1) % 3 === branch))) &&
            (n === 7 ? upto >= 7 : n <= upto) &&
            stage >= (n === 0 ? 0 : Math.ceil(n / 3));
          const open = () => select?.(node);
          return (
            <g key={n} transform={"translate(" + x + " " + y + ")"}>
              <motion.g
                className={select ? "clicknode" : ""}
                onPointerEnter={(e) => {
                  if (select && e.pointerType !== "touch") H(n);
                }}
                onPointerLeave={() => H(null)}
                onFocus={() => select && H(n)}
                onBlur={() => H(null)}
                role={select ? "button" : undefined}
                aria-label={
                  node.id + ", " + node.role + ", " + money(node.amount)
                }
                tabIndex={select ? 0 : undefined}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    open();
                  }
                }}
                onClick={() => {
                  H(null);
                  open();
                }}
                initial={reduced ? false : { opacity: 0, scale: 0.55 }}
                animate={{ opacity: active ? 1 : 0.16, scale: 1 }}
                transition={{
                  duration: 0.55,
                  ease,
                  delay: 0,
                }}
              >
                <motion.g
                  animate={{
                    scale:
                      selected === n
                        ? 1.17
                        : camera && c.txns[camera - 1]?.to.n === n
                          ? 1.1
                          : 1,
                  }}
                  transition={{ type: "spring", stiffness: 320, damping: 17 }}
                  onPointerMove={(e) => {
                    if (!select || reduced || e.pointerType !== "mouse") return;
                    const el = e.currentTarget,
                      b = el.getBoundingClientRect();
                    el.style.translate =
                      Math.max(
                        -4,
                        Math.min(4, (e.clientX - b.x - b.width / 2) * 0.16),
                      ) +
                      "px " +
                      Math.max(
                        -4,
                        Math.min(4, (e.clientY - b.y - b.height / 2) * 0.16),
                      ) +
                      "px";
                  }}
                  onPointerLeave={(e) =>
                    (e.currentTarget.style.translate = "0 0")
                  }
                  style={{ transition: "translate .18s ease-out" }}
                  whileHover={select ? { scale: 1.17 } : undefined}
                  whileTap={select ? { scale: 0.95 } : undefined}
                >
                  {selected === n && (
                    <circle
                      r={r * 1.48}
                      stroke="#00bca8"
                      fill="none"
                      strokeWidth="2"
                    />
                  )}
                  <circle r={r * 1.56} fill={h} opacity=".065" />
                  <circle
                    r={r * 1.54}
                    stroke={h}
                    opacity=".53"
                    strokeDasharray={main ? "2 5" : "2 4"}
                    fill="none"
                  />
                  <circle
                    r={r * 1.29}
                    fill={h}
                    fillOpacity=".13"
                    stroke={h}
                    strokeOpacity=".52"
                  />
                  <circle r={r + 2} fill="#fffcef" />
                  <circle
                    r={r}
                    fill={"url(#" + prefix + kind + ")"}
                    stroke={h}
                    strokeWidth="1.5"
                  />
                  <circle r={r - 3} fill="none" stroke="#fff" opacity=".27" />
                  <Icon
                    x={-icon / 2}
                    y={-icon / 2}
                    width={icon}
                    height={icon}
                    color="white"
                    strokeWidth={1.8}
                  />
                </motion.g>
                {select && hover === n && !vertical && (
                  <g
                    pointerEvents="none"
                    transform={
                      "translate(0 " + (y < 100 ? 101 : -r * 1.55 - 24) + ")"
                    }
                  >
                    <rect
                      x="-86"
                      y="-16"
                      width="172"
                      height="32"
                      rx="8"
                      fill="#213934"
                    />
                    <text
                      fontSize="14"
                      textAnchor="middle"
                      y="5"
                      fill="#fff8eb"
                    >
                      {node.role} · {node.related.length} transfers
                    </text>
                  </g>
                )}
                {labels && (
                  <g
                    textAnchor="middle"
                    className="nodeText"
                    transform={"translate(0 " + (r * 1.55 + 14) + ")"}
                  >
                    <text
                      fontWeight="800"
                      fontSize={vertical ? 14 : main ? 17 : 15}
                    >
                      {node.id}
                    </text>
                    <text
                      y={vertical ? 17 : 20}
                      fontSize={vertical ? 14 : main ? 16 : 15}
                      fontWeight="650"
                      fill={h}
                    >
                      {money(node.amount)}
                    </text>
                  </g>
                )}
              </motion.g>
            </g>
          );
        })}
      </motion.g>
    </svg>
  );
}
