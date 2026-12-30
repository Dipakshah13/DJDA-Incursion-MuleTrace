import React, { useState, useEffect, useContext, createContext } from "react";
import { Undo2, Redo2, Check, SlidersHorizontal } from "lucide-react";
import { record } from "./investigation";
import { cases } from "./data";
export const Edits = createContext(null);
export function useEdits({ St, G, log, notify }) {
  const [stack, setStack] = useState({ past: [], future: [] });
  const apply = (action, type) => {
    const { key, id, label } = action,
      value = type === "undo" ? action.before : action.after;
    try {
      localStorage.setItem(
        key,
        typeof value === "string" ? value : JSON.stringify(value),
      );
    } catch {
      notify("Local storage is unavailable");
      return false;
    }
    if (key === "mtReviews") St(value);
    if (key === "mtFlags") G(value);
    if (key.startsWith("mtNotes:"))
      window.dispatchEvent(
        new CustomEvent("mt-note", { detail: { key, value } }),
      );
    const msg =
      (type === "undo" ? "Undid · " : type === "redo" ? "Redid · " : "") +
      label;
    log(msg, id);
    notify(msg);
    setStack((s) => record(s, type ? { type } : action));
    return true;
  };
  const undo = stack.past.at(-1),
    redo = stack.future[0];
  const run = (type) => {
    const item = type === "undo" ? undo : redo;
    if (item) apply(item, type);
  };
  useEffect(() => {
    function key(e) {
      if (
        !(e.ctrlKey || e.metaKey) ||
        e.altKey ||
        e.target.closest?.("input,textarea,select,[contenteditable=true]") ||
        document.querySelector("dialog[open]")
      )
        return;
      const k = e.key.toLowerCase();
      if (k !== "z" && k !== "y") return;
      e.preventDefault();
      run(k === "y" || e.shiftKey ? "redo" : "undo");
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  return { apply, undo, redo, run };
}
export function UndoBar() {
  const { undo, redo, run } = useContext(Edits);
  return (
    <div className="undo4" role="group" aria-label="Investigation history">
      {[
        [undo, "Undo", Undo2],
        [redo, "Redo", Redo2],
      ].map(([item, label, Icon]) => (
        <button
          key={label}
          disabled={!item}
          onClick={() => run(label.toLowerCase())}
          title={label + (item ? " " + item.label : "")}
        >
          <Icon />
          {label}
        </button>
      ))}
    </div>
  );
}
export function LayoutOptions({ prefs, patch, close }) {
  const widgets = prefs.widgets || {};
  return (
    <div className="layout4">
      <p>
        Choose what appears alongside the money trail. Your layout stays in this
        browser.
      </p>
      {[
        ["summary", "Summary totals"],
        ["priority", "Priority cases"],
        ["activity", "Transfer activity"],
        ["queue", "Review queue"],
      ].map(([key, label]) => (
        <button
          className="between"
          key={key}
          role="switch"
          aria-checked={widgets[key] !== false}
          onClick={() =>
            patch({ widgets: { ...widgets, [key]: widgets[key] === false } })
          }
        >
          {label}
          <span>{widgets[key] !== false && <Check />}</span>
        </button>
      ))}
      <div className="between">
        <button className="link" onClick={() => patch({ widgets: {} })}>
          Restore defaults
        </button>
        <button className="solid" onClick={close}>
          Done
        </button>
      </div>
    </div>
  );
}
export function Filters({ filters, set, reset }) {
  const [show, S] = useState(false),
    count = Object.values(filters).filter(Boolean).length;
  return (
    <div className="advanced4">
      <div className="between">
        <button className="link" aria-expanded={show} onClick={() => S(!show)}>
          <SlidersHorizontal />
          Advanced filters{count ? " · " + count : ""}
        </button>
        <button onClick={reset}>Reset all</button>
      </div>
      {show && (
        <div className="fields4">
          {["minimum", "maximum", "risk"].map((f, i) => (
            <label key={f}>
              {["Minimum ₹", "Maximum ₹", "Minimum risk"][i]}
              <input
                type="number"
                min={0}
                max={i === 2 ? 100 : undefined}
                value={filters[f]}
                placeholder={i === 1 ? "Any" : "0"}
                onChange={(e) => set({ ...filters, [f]: e.target.value })}
              />
            </label>
          ))}
          <label>
            Case date
            <select
              value={filters.date}
              onChange={(e) => set({ ...filters, date: e.target.value })}
            >
              <option value="">Any date</option>
              {cases.map((c) => (
                <option key={c.id}>{c.date}</option>
              ))}
            </select>
          </label>
          <label>
            <input
              type="checkbox"
              checked={filters.device}
              onChange={(e) => set({ ...filters, device: e.target.checked })}
            />
            3+ accounts on one device
          </label>
        </div>
      )}
    </div>
  );
}
export function SignalArt({ error = false }) {
  return (
    <svg
      className="signal4"
      width="136"
      height="80"
      viewBox="0 0 136 80"
      aria-hidden
      fill="none"
    >
      {Array.from({ length: 13 }, (_, i) => (
        <path
          key={i}
          d={
            "M2 42 C34 " +
            i * 5 +
            " 46 " +
            (92 - i * 4) +
            " 73 34 S116 " +
            i * 6 +
            " 134 39"
          }
          stroke="var(--teal)"
          strokeWidth=".8"
          opacity=".56"
        />
      ))}
      <circle
        cx="65"
        cy="36"
        r="32"
        stroke="var(--berry)"
        strokeDasharray="2 5"
      />
      <g stroke="var(--berry)" strokeWidth="3" strokeLinecap="round">
        <path d="m83 53 17 16" />
        <circle cx="65" cy="36" r="24" fill="var(--card)" />
        {error ? (
          <path d="M65 24v13 M65 46v1" />
        ) : (
          <>
            <circle cx="65" cy="36" r="10" strokeWidth="1.2" />
            <circle cx="65" cy="36" r="2" />
          </>
        )}
      </g>
    </svg>
  );
}
