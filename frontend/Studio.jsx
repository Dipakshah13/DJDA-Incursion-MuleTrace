import React, { useState, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ArrowRight,
  ArrowLeft,
  Maximize,
  Minimize,
  Play,
  Pause,
  X,
  RotateCcw,
  MonitorPlay,
  FileText,
  Scan,
  Box,
} from "lucide-react";
import Graph from "./Graph";
import { WireModel } from "./Controls";
import { money, report } from "./data";
import { useMotionPreference } from "./motionPreference";
const chapters = ["Case", "Replay", "Links", "Ring DNA", "Evidence"];
export default function Studio({ c, vertical, close, open }) {
  const reduce = useMotionPreference();
  const [step, setStep] = useState(0),
    [position, seek] = useState(0),
    [play, run] = useState(false),
    [selected, inspect] = useState(null),
    [links, toggle] = useState(true),
    [ring, show] = useState(true),
    [full, screen] = useState(!!document.fullscreenElement),
    [failed, fail] = useState(false);
  const frame = useRef(),
    owner = useRef(false);
  const jump = (i) => {
    if (i < 0 || i > 4) return;
    setStep(i);
    seek(0);
    run(i === 1 && !reduce);
    inspect(null);
    toggle(true);
    show(true);
    frame.current?.scrollTo(0, 0);
  };
  const togglePlay = () => {
    if (position === 9) seek(0);
    run(!play);
  };
  useEffect(() => {
    const state = () => screen(!!document.fullscreenElement);
    document.addEventListener("fullscreenchange", state);
    return () => {
      document.removeEventListener("fullscreenchange", state);
      if (owner.current && document.fullscreenElement)
        document.exitFullscreen().catch(() => {});
    };
  }, []);
  const expand = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else {
        await frame.current.requestFullscreen();
        owner.current = true;
      }
    } catch {
      fail(true);
    }
  };
  useEffect(() => {
    const key = (e) => {
      if (e.target.matches("input,select,textarea")) return;
      if (["ArrowRight", "ArrowLeft"].includes(e.key)) {
        e.preventDefault();
        jump(step + (e.key === "ArrowRight" ? 1 : -1));
      }
    };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [step, reduce]);
  useEffect(() => {
    if (!play) return;
    const id = setTimeout(
      () => (position === 9 ? run(false) : seek(position + 1)),
      1350,
    );
    return () => clearTimeout(id);
  }, [position, play]);
  const t = c.txns[position - 1],
    node = selected || c.nodes[0],
    volume = step === 3 && ring;
  const titles = [
    "Follow the funds",
    ["The source", "The split", "The hop", "The merge"][
      Math.ceil(position / 3)
    ],
    "Shared devices",
    "Ring DNA",
    "Review the trail",
  ];
  const narrative = [
    money(c.amount) +
      " moved through eight accounts in " +
      c.duration +
      ". Select any account to inspect its role.",
    t
      ? report(c)[Math.ceil(position / 3) - 1].text
      : "Watch the transfers in order. Pause or use the timeline to inspect a payment.",
    c.shared.length +
      " accounts used " +
      c.device +
      ". The next three share beneficiary " +
      c.beneficiary +
      ". Review these links alongside the transfers.",
    "The nine transfers form a three-branch pattern. Turquoise traces the first two stages. Rose marks the final merge.",
    "All three branches led to " +
      c.nodes[7].id +
      ". Review the source records before deciding whether to escalate.",
  ];
  return (
    <div ref={frame} className="studio4" data-lenis-prevent>
      <div className="studioTop4 between">
        <strong>
          <MonitorPlay />
          MuleTrace <span>/ Guided demo</span>
        </strong>
        <div>
          <span>{c.id} · Synthetic data</span>
          {failed && (
            <span role="status" className="fallback4">
              Using full window
            </span>
          )}
          {document.fullscreenEnabled && !failed && (
            <button
              title={full ? "Exit fullscreen" : "Enter fullscreen"}
              aria-label={full ? "Exit fullscreen" : "Enter fullscreen"}
              onClick={expand}
            >
              {full ? <Minimize /> : <Maximize />}
            </button>
          )}
          <button
            title="Close presentation"
            aria-label="Close presentation"
            onClick={close}
          >
            <X />
          </button>
        </div>
      </div>
      <div className="studioBody4">
        <div className="script4">
          <div className="cue4">
            0{step + 1} / 05 &nbsp; · &nbsp; {chapters[step]}
          </div>
          <motion.h2
            key={titles[step]}
            initial={reduce ? false : { opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.42 }}
            aria-live="polite"
          >
            {titles[step]}
            <em>.</em>
          </motion.h2>
          <p>{narrative[step]}</p>
          {step === 0 && (
            <div className="stat4">
              <b>
                {c.risk}
                <small>/100</small>
              </b>
              Illustrative risk score
            </div>
          )}
          {step === 1 && (
            <div className="cue4">
              {position} / 9 transfers · {t?.time || c.time + ":00"} IST
            </div>
          )}
          {step === 2 && (
            <button
              className="glass4"
              aria-pressed={links}
              onClick={() => toggle(!links)}
            >
              <Scan />
              {links ? "Hide links" : "Reveal links"}
            </button>
          )}
          {step === 3 && (
            <button className="glass4" onClick={() => show(!ring)}>
              <Box />
              {ring ? "Show network" : "Show 3D ring"}
            </button>
          )}
          {step === 4 && (
            <button className="glass4" onClick={() => open("Case Autopilot")}>
              <FileText />
              Open case report
            </button>
          )}
        </div>
        <div className="stage4">
          <div className="stageInfo4">
            <span>{c.date} · IST</span>
            <span>
              {volume ? "3D fingerprint" : money(c.amount) + " traced"}
            </span>
          </div>
          <div className={"viz4" + (volume ? " showing4" : "")}>
            <div className="flat4" inert={volume}>
              <Graph
                c={c}
                vertical={vertical}
                story
                labels
                links={step === 2 && links}
                camera={step === 1 ? position : 0}
                upto={step === 1 ? position : 9}
                paused={step === 1 ? !play : volume}
                select={step === 0 || step === 2 ? inspect : undefined}
                selected={selected?.n}
              />
            </div>
            <AnimatePresence>
              {volume && (
                <motion.div
                  className="wire4"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: reduce ? 0 : 0.25 }}
                >
                  <WireModel c={c} morph vertical={vertical} />
                </motion.div>
              )}
            </AnimatePresence>
          </div>
          <div className="caption4">
            {step === 0 && (
              <>
                <strong>
                  {node.id} · {node.role}
                </strong>
                <span>{money(node.amount)}</span>
              </>
            )}
            {step === 1 && (
              <>
                <button
                  onClick={togglePlay}
                  aria-label={
                    play ? "Pause" : position === 9 ? "Restart" : "Play"
                  }
                >
                  {play ? <Pause /> : position === 9 ? <RotateCcw /> : <Play />}
                </button>
                <input
                  aria-label="Seek transfer"
                  type="range"
                  min="0"
                  max="9"
                  step="1"
                  value={position}
                  onChange={(e) => {
                    run(false);
                    seek(+e.target.value);
                  }}
                />
                <strong>{t ? t.id + " · " + money(t.amount) : "Source"}</strong>
              </>
            )}
            {step === 2 && (
              <>
                <strong>{selected ? selected.id : "Shared device"}</strong>
                <span>{selected ? selected.device : c.device}</span>
              </>
            )}
            {step === 3 && (
              <>
                <strong>3 branches</strong>
                <span>8 accounts · 9 transfers</span>
              </>
            )}
            {step === 4 &&
              report(c).map(({ records }, i) => (
                <button
                  key={i}
                  title={"Open " + records[0].id}
                  onClick={() => open(records[0])}
                >
                  {records[0].stage} · {records[0].id}
                </button>
              ))}
          </div>
        </div>
      </div>
      <div className="studioNav4">
        <button
          aria-label="Previous chapter"
          className="glass4"
          disabled={!step}
          onClick={() => jump(step - 1)}
        >
          <ArrowLeft />
        </button>
        <div className="chapters4">
          {chapters.map((name, i) => (
            <button
              key={name}
              aria-label={name}
              aria-current={i === step ? "step" : undefined}
              onClick={() => jump(i)}
            >
              <span>0{i + 1}</span>
              <b>{name}</b>
            </button>
          ))}
        </div>
        <button
          className="next4"
          onClick={() => (step === 4 ? open("Evidence vault") : jump(step + 1))}
        >
          {step === 4 ? "Evidence vault" : "Next"}
          <ArrowRight />
        </button>
      </div>
    </div>
  );
}
