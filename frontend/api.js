const API_BASE = "/api/v1";

function toFrontendCase(alert, graph, idx) {
  const rawNodes = (graph?.nodes || []).slice(0, 8).map((n) => n.data || n);
  const baseNodes = rawNodes.map((n, i) => ({
    id: String(n.id || n.label || alert.account_id),
    amount: Math.round(n.total_inflow || n.total_outflow || 0),
    base: Math.round((n.total_inflow || 0) * 0.35),
    risk: Math.round(n.risk_score ?? (n.id === alert.account_id ? alert.risk_score : 0)),
    device: n.device_id || null,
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
      amount: 0,
      base: 0,
      risk: Math.round(alert.risk_score || 0),
      device: null,
      role: "Intermediary",
      n: 0,
      related: [],
    });
  }

  const nodes = [...baseNodes];
  while (nodes.length < 8) {
    const j = nodes.length;
    const src = baseNodes[j % baseNodes.length];
    nodes.push({
      ...src,
      n: j,
      role: j === 7 ? "Destination" : "Intermediary",
      related: [],
    });
  }

  const nodeMap = new Map(nodes.map((n) => [n.id, n]));
  const txns = (graph?.edges || []).slice(0, 60).map((rawE, i) => {
    const e = rawE.data || rawE;
    return {
      id: e.id || e.transaction_id || `TXN-${idx}-${i}`,
      from: nodeMap.get(e.source) || nodes[0],
      to: nodeMap.get(e.target) || nodes[1],
      amount: Math.round(e.amount || 0),
      time: (e.timestamp || "").slice(11, 16) || "00:00",
      stage: i < 3 ? "Split" : i < 6 ? "Hop" : "Merge",
    };
  });

  nodes.forEach((n) => {
    n.related = txns.filter((t) => t.from === n || t.to === n);
    if (!n.amount) {
      const inflow = txns
        .filter((t) => t.to === n)
        .reduce((sum, t) => sum + t.amount, 0);
      const outflow = txns
        .filter((t) => t.from === n)
        .reduce((sum, t) => sum + t.amount, 0);
      n.amount = inflow || outflow || 0;
      n.base = Math.round((inflow || n.amount) * 0.35);
    }
  });

  const totalAmount = txns.reduce((sum, t) => sum + t.amount, 0);
  const created = alert.created_at || "";
  return {
    id: alert.alert_id,
    accountId: alert.account_id,
    amount: totalAmount,
    risk: Math.round(alert.risk_score || 0),
    confidence: Math.round(alert.confidence ?? 0),
    date: created.slice(0, 10),
    time: created.slice(11, 16),
    nodes,
    txns,
    shared: [],
    device: null,
    beneficiary: null,
    duration: "Live DB",
    signals: alert.signals || [],
    backendSynced: true,
  };
}

export async function fetchBackendCases() {
  try {
    const res = await fetch(`${API_BASE}/alerts?limit=25`);
    if (!res.ok) {
      return { ok: false, error: `Backend /alerts returned HTTP ${res.status}`, cases: [] };
    }
    const data = await res.json();
    const alerts = data.items || [];
    if (!alerts.length) {
      return { ok: true, cases: [] };
    }

    const cases = await Promise.all(
      alerts.map(async (alert, idx) => {
        const gRes = await fetch(
          `${API_BASE}/graph/${encodeURIComponent(alert.account_id)}?hops=2`,
        );
        const graph = gRes.ok ? await gRes.json() : null;
        return toFrontendCase(alert, graph, idx);
      }),
    );
    return { ok: true, cases };
  } catch (err) {
    return { ok: false, error: err?.message || "Backend unreachable", cases: [] };
  }
}

export async function syncFileToBackend(file) {
  if (!file || !/\.(csv|json)$/i.test(file.name)) {
    throw new Error("Only .csv and .json files are supported.");
  }
  const form = new FormData();
  form.append("file", file);
  const ingestRes = await fetch(`${API_BASE}/data/ingest?replace=true`, {
    method: "POST",
    body: form,
  });
  if (!ingestRes.ok) {
    const errBody = await ingestRes.json().catch(() => ({}));
    throw new Error(errBody.detail || `Ingest failed (HTTP ${ingestRes.status})`);
  }
  const detRes = await fetch(`${API_BASE}/detection/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
  if (!detRes.ok) {
    const errBody = await detRes.json().catch(() => ({}));
    throw new Error(errBody.detail || `Detection failed (HTTP ${detRes.status})`);
  }
  return await fetchBackendCases();
}

export async function loadDemoDataset() {
  const res = await fetch(`${API_BASE}/data/load-demo`, { method: "POST" });
  const errBody = res.ok ? null : await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(errBody?.detail || `Load demo failed (HTTP ${res.status})`);
  }
  const [casesRes, txRes] = await Promise.all([
    fetchBackendCases(),
    fetchTransactions(100),
  ]);
  return { casesRes, transactions: txRes.items || [] };
}

export async function fetchComplaints() {
  const res = await fetch(`${API_BASE}/complaints`);
  if (!res.ok) throw new Error(`Complaints API failed (HTTP ${res.status})`);
  return await res.json();
}

export async function createComplaint(payload) {
  const res = await fetch(`${API_BASE}/complaints`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || `Create complaint failed (HTTP ${res.status})`);
  return body;
}

export async function fetchTransactions(limit = 50) {
  const res = await fetch(`${API_BASE}/transactions?limit=${limit}`);
  if (!res.ok) throw new Error(`Transactions API failed (HTTP ${res.status})`);
  return await res.json();
}

export async function fetchRescue(complaintId, at) {
  const q = at ? `?at=${encodeURIComponent(at)}` : "";
  const res = await fetch(`${API_BASE}/rescue/${encodeURIComponent(complaintId)}${q}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Rescue API failed (HTTP ${res.status})`);
  }
  return await res.json();
}

export async function decideHold(holdId, status, note) {
  const res = await fetch(`${API_BASE}/holds/${encodeURIComponent(holdId)}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status, note }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Hold decision failed (HTTP ${res.status})`);
  }
  return await res.json();
}

export async function fetchModelMetrics() {
  const res = await fetch(`${API_BASE}/metrics/model`);
  if (!res.ok) throw new Error(`Model metrics failed (HTTP ${res.status})`);
  return await res.json();
}

export async function fetchAlertDetails(alertId) {
  const res = await fetch(`${API_BASE}/alerts/${encodeURIComponent(alertId)}/details`);
  if (!res.ok) throw new Error(`Alert details failed (HTTP ${res.status})`);
  return await res.json();
}

export async function fetchWatchlist() {
  const res = await fetch(`${API_BASE}/watchlist`);
  if (!res.ok) throw new Error(`Watchlist failed (HTTP ${res.status})`);
  return await res.json();
}

export async function runSandbox(params) {
  const res = await fetch(`${API_BASE}/sandbox/simulate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Sandbox failed (HTTP ${res.status})`);
  }
  return await res.json();
}

export async function fetchCaseSummary(alertId) {
  const res = await fetch(`${API_BASE}/cases/${encodeURIComponent(alertId)}/summary`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`Case summary failed (HTTP ${res.status})`);
  return await res.json();
}

export async function loginUser(username, password, totpCode) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password, totp_code: totpCode || null }),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || `Login failed (HTTP ${res.status})`);
  return body;
}

export async function logoutUser() {
  await fetch(`${API_BASE}/auth/logout`, { method: "POST" });
}

export async function getMe() {
  const res = await fetch(`${API_BASE}/auth/me`);
  if (!res.ok) return null;
  return await res.json();
}

export async function fetchAccounts(limit = 20) {
  const res = await fetch(`${API_BASE}/accounts?limit=${limit}`);
  if (!res.ok) throw new Error(`Accounts failed (HTTP ${res.status})`);
  return await res.json();
}

export async function revealAccountPii(accountId, reason) {
  const res = await fetch(`${API_BASE}/accounts/${encodeURIComponent(accountId)}/reveal`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason }),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || `Reveal failed (HTTP ${res.status})`);
  return body;
}

export async function fetchAuditLog() {
  const res = await fetch(`${API_BASE}/audit`);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || `Audit failed (HTTP ${res.status})`);
  return body;
}

export async function verifyAuditLog() {
  const res = await fetch(`${API_BASE}/audit/verify`);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.detail || `Verify failed (HTTP ${res.status})`);
  return body;
}
