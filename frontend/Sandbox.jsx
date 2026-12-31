import React, { useState, useEffect, useMemo } from "react";
import { Play, AlertCircle } from "lucide-react";
import { runSandbox } from "./api";
import { money } from "./data";
import Explore from "./Explore";

export function SandboxView() {
  const [params, setParams] = useState({
    amount: 100000,
    splits: 3,
    hops: 2,
    delay_minutes: 4,
    shared_device: true,
    cashout_percent: 20,
  });
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (nextParams = params) => {
    setBusy(true);
    setError("");
    try {
      setResult(await runSandbox(nextParams));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      submit(params);
    }, 280);
    return () => clearTimeout(timer);
  }, [params]);

  const sandboxDataset = useMemo(() => {
    if (!result?.edges?.length) return null;
    return {
      rows: result.edges.map((e) => ({
        transaction_id: e.id,
        sender_id: e.source,
        receiver_id: e.target,
        amount: e.amount,
        timestamp: e.timestamp,
        remarks:
          e.target === "SBX_EXT"
            ? "Cash-out to external account"
            : e.source === "SBX_VICTIM"
              ? "Initial fraud inflow"
              : "Simulated mule hop",
      })),
    };
  }, [result]);

  return (
    <div className="wrapper hub">
      <div className="pageTitle between">
        <div>
          <div className="overline">In-memory simulation · Synthetic only</div>
          <h1>Beat the System</h1>
        </div>
        <button className="solid" onClick={() => submit(params)} disabled={busy}>
          <Play size={15} /> {busy ? "Simulating…" : "Run simulation"}
        </button>
      </div>

      {error && (
        <div role="alert" className="invalid" style={{ marginBottom: 16 }}>
          <AlertCircle size={16} /> {error}
        </div>
      )}

      <div className="paper block3" style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))" }}>
        <label>
          Amount ({money(params.amount)})
          <input type="range" min={10000} max={500000} step={10000} value={params.amount}
            onChange={(e) => setParams({ ...params, amount: Number(e.target.value) })} style={{ width: "100%" }} />
        </label>
        <label>
          Splits ({params.splits})
          <input type="range" min={1} max={6} value={params.splits}
            onChange={(e) => setParams({ ...params, splits: Number(e.target.value) })} style={{ width: "100%" }} />
        </label>
        <label>
          Hops ({params.hops})
          <input type="range" min={1} max={4} value={params.hops}
            onChange={(e) => setParams({ ...params, hops: Number(e.target.value) })} style={{ width: "100%" }} />
        </label>
        <label>
          Delay ({params.delay_minutes} min)
          <input type="range" min={1} max={120} value={params.delay_minutes}
            onChange={(e) => setParams({ ...params, delay_minutes: Number(e.target.value) })} style={{ width: "100%" }} />
        </label>
        <label>
          Cash-out ({params.cashout_percent}%)
          <input type="range" min={0} max={100} step={5} value={params.cashout_percent}
            onChange={(e) => setParams({ ...params, cashout_percent: Number(e.target.value) })} style={{ width: "100%" }} />
        </label>
        <label style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <input type="checkbox" checked={params.shared_device}
            onChange={(e) => setParams({ ...params, shared_device: e.target.checked })} />
          Shared device across ring
        </label>
      </div>

      {result && (
        <>
          <section className="globalstats" style={{ marginTop: 16 }}>
            <div>
              <span>Caught accounts</span>
              <b>{result.caught.length}</b>
            </div>
            <div>
              <span>Missed accounts</span>
              <b>{result.missed.length}</b>
            </div>
            <div>
              <span>Recoverable</span>
              <b>{money(result.recoverable)}</b>
            </div>
            <div>
              <span>Graph nodes / edges</span>
              <b>{result.nodes.length} / {result.edges.length}</b>
            </div>
          </section>

          {sandboxDataset && (
            <div style={{ marginTop: 16 }}>
              <Explore dataset={sandboxDataset} />
            </div>
          )}
        </>
      )}
    </div>
  );
}
