const API_BASE = "/api/v1";

function toFrontendCase(alert, graph, idx) {
  const shared = [1, 2];
  const device = `DV-${7400 + idx}`;
  const beneficiary = `BN-${1000 + idx}`;
  const rawNodes = (graph?.nodes || []).slice(0, 8).map((n) => n.data || n);
  const baseNodes = rawNodes.map((n, i) => ({
    id: String(n.id || n.label || alert.account_id),
    amount: Math.round(n.total_inflow || n.total_outflow || 10000),
    base: Math.round((n.total_inflow || 10000) * 0.35),
    risk: Math.round(n.risk_score || (n.id === alert.account_id ? alert.risk_score : 25)),
    device: shared.includes(i) ? device : `DV-${6100 + idx * 10 + i}`,
    role:
      n.id === alert.account_id
        ? "Intermediary"
        : i === 0
          ? "Source"
          : "Destination",
    n: i,
    related: [],
  }));

  if (!baseNodes.length) {
    baseNodes.push({
      id: alert.account_id,
      amount: 50000,
      base: 15000,
      risk: Math.round(alert.risk_score || 50),
      device,
      role: "Intermediary",
      n: 0,
      related: [],
    });
  }

  // Ensure 8 node slots for legacy 8-node views (Explore, Studio, Story)
  const nodes = [...baseNodes];
  while (nodes.length < 8) {
    const j = nodes.length;
    const src = baseNodes[j % baseNodes.length];
    nodes.push({
      ...src,
      n: j,
      device: shared.includes(j) ? device : `DV-${6100 + idx * 10 + j}`,
      role: j === 7 ? "Destination" : "Intermediary",
      related: [],
    });
  }

  const nodeMap = new Map(nodes.map((n) => [n.id, n]));
  const txns = (graph?.edges || []).slice(0, 20).map((rawE, i) => {
    const e = rawE.data || rawE;
    return {
      id: e.id || e.transaction_id || `TXN-${idx}-${i}`,
      from: nodeMap.get(e.source) || nodes[0],
      to: nodeMap.get(e.target) || nodes[1],
      amount: Math.round(e.amount || 0),
      time: (e.timestamp || "").slice(11, 16) || "10:00",
      stage: i < 3 ? "Split" : i < 6 ? "Hop" : "Merge",
    };
  });

  nodes.forEach((n) => {
    n.related = txns.filter((t) => t.from === n || t.to === n);
  });

  const totalAmount = txns.reduce((sum, t) => sum + t.amount, 0) || 50000;
  const created = alert.created_at || "2026-12-30T10:00:00";
  return {
    id: alert.alert_id || `ALT-${alert.account_id}`,
    accountId: alert.account_id,
    amount: totalAmount,
    risk: Math.round(alert.risk_score || 0),
    confidence: alert.risk_score >= 80 ? 88 : 74,
    date: created.slice(0, 10),
    time: created.slice(11, 16) || "10:00",
    nodes,
    txns,
    shared,
    device,
    beneficiary,
    duration: "Live DB",
    signals: alert.signals || [],
    backendSynced: true,
  };
}

export async function fetchBackendCases() {
  try {
    const res = await fetch(`${API_BASE}/alerts?limit=12`);
    if (!res.ok) return null;
    const data = await res.json();
    const alerts = data.items || data.alerts || [];
    if (!alerts.length) return [];

    const cases = await Promise.all(
      alerts.map(async (alert, idx) => {
        try {
          const gRes = await fetch(
            `${API_BASE}/graph/${encodeURIComponent(alert.account_id)}?hops=2`,
          );
          const graph = gRes.ok ? await gRes.json() : null;
          return toFrontendCase(alert, graph, idx);
        } catch {
          return toFrontendCase(alert, null, idx);
        }
      }),
    );
    return cases;
  } catch {
    return null;
  }
}

export async function syncFileToBackend(file) {
  if (!file || !/\.csv$/i.test(file.name)) return null;
  const form = new FormData();
  form.append("file", file);
  const ingestRes = await fetch(`${API_BASE}/data/ingest`, {
    method: "POST",
    body: form,
  });
  if (!ingestRes.ok) return null;
  const detRes = await fetch(`${API_BASE}/detection/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
  if (!detRes.ok) return null;
  return await fetchBackendCases();
}
