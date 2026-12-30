export const initialFilters = {
  minimum: "",
  maximum: "",
  risk: "",
  date: "",
  device: false,
};
export function matches(c, term, f) {
  const text = [
    c.id,
    c.beneficiary,
    c.date,
    c.amount,
    ...c.nodes.flatMap((n) => [n.id, n.device, n.role]),
    ...c.txns.flatMap((t) => [t.id, t.time, t.stage, t.amount]),
  ]
    .join(" ")
    .toLowerCase();
  return (
    term
      .toLowerCase()
      .trim()
      .split(/\s+/)
      .every((k) => text.includes(k.replace(/[₹,]/g, ""))) &&
    (!f.date || f.date === c.date) &&
    (!f.minimum || c.amount >= +f.minimum) &&
    (!f.maximum || c.amount <= +f.maximum) &&
    (!f.risk || c.risk >= +f.risk) &&
    (!f.device || c.shared.length >= 3)
  );
}
export function record(s, a) {
  if (a.type === "undo")
    return s.past.length
      ? { past: s.past.slice(0, -1), future: [s.past.at(-1), ...s.future] }
      : s;
  if (a.type === "redo")
    return s.future.length
      ? { past: [...s.past, s.future[0]], future: s.future.slice(1) }
      : s;
  return { past: [...s.past.slice(-49), a], future: [] };
}
