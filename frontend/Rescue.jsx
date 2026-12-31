import React, { useEffect, useState } from "react";
import { ShieldAlert, Play, Pause, Check, X, Clock3, AlertCircle, PlusCircle } from "lucide-react";
import { createComplaint, decideHold, fetchComplaints, fetchRescue, fetchTransactions } from "./api";
import { money } from "./data";

export function RescueView({ notify }) {
  const [complaints, setComplaints] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [rescue, setRescue] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [stepIdx, setStepIdx] = useState(null);
  const [playing, setPlaying] = useState(false);
  const [confirming, setConfirming] = useState(null);
  const [note, setNote] = useState("");
  const [showLodge, setShowLodge] = useState(false);
  const [txOptions, setTxOptions] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [form, setForm] = useState({
    complaint_id: `CMP_${Math.floor(100 + Math.random() * 900)}`,
    victim_account: "",
    txn_id: "",
    reported_at: new Date().toISOString(),
  });

  const loadComplaints = (selectId) =>
    fetchComplaints()
      .then((d) => {
        const list = d.complaints || [];
        setComplaints(list);
        if (selectId) {
          setSelectedId(selectId);
        } else if (list.length) {
          setSelectedId(list[0].complaint_id);
        } else {
          setShowLodge(true);
        }
        setLoading(false);
      })
      .catch((e) => {
        setError(e.message);
        setLoading(false);
      });

  useEffect(() => {
    loadComplaints();
    fetchTransactions(50)
      .then((d) => {
        const items = d.items || [];
        setTxOptions(items);
        if (items.length) {
          const first = items[items.length - 1];
          setForm((prev) => ({
            ...prev,
            victim_account: prev.victim_account || first.sender_account,
            txn_id: prev.txn_id || first.transaction_id,
            reported_at: first.timestamp || prev.reported_at,
          }));
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    setError("");
    fetchRescue(selectedId)
      .then((d) => {
        setRescue(d);
        setStepIdx(d.timeline?.length ? d.timeline.length - 1 : 0);
      })
      .catch((e) => setError(e.message));
  }, [selectedId]);

  useEffect(() => {
    if (!playing || !rescue?.timeline?.length) return;
    const t = setTimeout(() => {
      setStepIdx((cur) => {
        const next = (cur ?? 0) + 1;
        if (next >= rescue.timeline.length) {
          setPlaying(false);
          return rescue.timeline.length - 1;
        }
        fetchRescue(selectedId, rescue.timeline[next].time).then(setRescue).catch(() => {});
        return next;
      });
    }, 900);
    return () => clearTimeout(t);
  }, [playing, stepIdx, rescue, selectedId]);

  const handleDecision = async (holdId, decision) => {
    try {
      const updated = await decideHold(holdId, decision, note || `Analyst ${decision}`);
      setRescue((prev) => ({
        ...prev,
        holds: prev.holds.map((h) => (h.hold_id === holdId ? { ...h, ...updated } : h)),
      }));
      setConfirming(null);
      setNote("");
      notify?.(`Hold ${holdId} ${decision}`);
    } catch (e) {
      setError(e.message);
    }
  };

  const handleLodgeComplaint = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const created = await createComplaint({
        complaint_id: form.complaint_id.trim(),
        victim_account: form.victim_account.trim(),
        txn_id: form.txn_id.trim(),
        reported_at: form.reported_at.trim(),
      });
      notify?.(`Complaint ${created.complaint_id} filed`);
      setShowLodge(false);
      setForm((prev) => ({
        ...prev,
        complaint_id: `CMP_${Math.floor(100 + Math.random() * 900)}`,
      }));
      await loadComplaints(created.complaint_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <div className="wrapper hub"><p>Loading complaints…</p></div>;

  return (
    <div className="wrapper hub">
      <div className="pageTitle between">
        <div>
          <div className="overline">Golden Hour · FIFO Money Trace</div>
          <h1>Rescue &amp; Hold Suggestions</h1>
        </div>
        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          {complaints.length > 0 && (
            <select
              aria-label="Select complaint"
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
            >
              {complaints.map((c) => (
                <option key={c.complaint_id} value={c.complaint_id}>
                  {c.complaint_id} · {c.victim_account} ({c.txn_id})
                </option>
              ))}
            </select>
          )}
          <button
            className="solid"
            type="button"
            onClick={() => setShowLodge((v) => !v)}
          >
            <PlusCircle size={15} /> {showLodge ? "Close form" : "Lodge complaint"}
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="invalid" style={{ marginBottom: 16 }}>
          <AlertCircle size={16} /> {error}
        </div>
      )}

      {showLodge && (
        <form
          onSubmit={handleLodgeComplaint}
          className="paper block3"
          style={{ marginBottom: 16, display: "grid", gap: 12 }}
        >
          <div className="between">
            <h3 style={{ margin: 0 }}>Lodge a Victim Complaint</h3>
            {txOptions.length > 0 && (
              <select
                aria-label="Quick-fill from stored transaction"
                value={form.txn_id}
                onChange={(e) => {
                  const tx = txOptions.find((t) => t.transaction_id === e.target.value);
                  if (tx) {
                    setForm((prev) => ({
                      ...prev,
                      victim_account: tx.sender_account,
                      txn_id: tx.transaction_id,
                      reported_at: tx.timestamp,
                    }));
                  }
                }}
              >
                {txOptions.map((tx) => (
                  <option key={tx.transaction_id} value={tx.transaction_id}>
                    {tx.transaction_id}: {tx.sender_account} → {tx.receiver_account} ({money(tx.amount)})
                  </option>
                ))}
              </select>
            )}
          </div>
          <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))" }}>
            <label>
              Complaint ID
              <input
                required
                value={form.complaint_id}
                onChange={(e) => setForm({ ...form, complaint_id: e.target.value })}
                placeholder="CMP_DEMO_001"
              />
            </label>
            <label>
              Victim Account
              <input
                required
                value={form.victim_account}
                onChange={(e) => setForm({ ...form, victim_account: e.target.value })}
                placeholder="SYNTH_ACC_001"
              />
            </label>
            <label>
              Disputed Transaction ID
              <input
                required
                value={form.txn_id}
                onChange={(e) => setForm({ ...form, txn_id: e.target.value })}
                placeholder="SYNTH_TX_001"
              />
            </label>
            <label>
              Reported At (ISO Timestamp)
              <input
                required
                value={form.reported_at}
                onChange={(e) => setForm({ ...form, reported_at: e.target.value })}
                placeholder="2026-12-29T09:15:00Z"
              />
            </label>
          </div>
          <div>
            <button className="solid" type="submit" disabled={submitting}>
              {submitting ? "Filing complaint…" : "File Complaint & Trace"}
            </button>
          </div>
        </form>
      )}

      {!complaints.length && !error && !showLodge && (
        <div className="paper block3">
          <h3>No complaints filed yet</h3>
          <p>File or ingest complaints to run FIFO Golden Hour rescue tracing.</p>
        </div>
      )}

      {rescue && (
        <>
          <section className="globalstats" aria-label="Rescue summary">
            <div>
              <span><ShieldAlert /> Can still be held</span>
              <b>{money(rescue.recoverable)}</b>
            </div>
            <div>
              <span>Disputed amount</span>
              <b>{money(rescue.disputed)}</b>
            </div>
            <div>
              <span>Cashed out</span>
              <b>{money(rescue.cashed_out)}</b>
            </div>
            <div>
              <span>Invariant check</span>
              <b>{rescue.recoverable + rescue.cashed_out === rescue.disputed ? "Balanced" : "Mismatch"}</b>
            </div>
          </section>

          {rescue.timeline?.length > 1 && (
            <div className="paper block3" style={{ marginTop: 16, padding: 16 }}>
              <div className="between">
                <span><Clock3 size={15} /> Trace time: {rescue.at}</span>
                <button
                  className="outline"
                  onClick={() => {
                    if (!playing && stepIdx >= rescue.timeline.length - 1) setStepIdx(0);
                    setPlaying(!playing);
                  }}
                >
                  {playing ? <Pause size={15} /> : <Play size={15} />}
                  {playing ? "Pause" : "Replay"}
                </button>
              </div>
              <input
                type="range"
                aria-label="Trace timeline"
                min={0}
                max={rescue.timeline.length - 1}
                value={stepIdx ?? rescue.timeline.length - 1}
                onChange={(e) => {
                  const idx = Number(e.target.value);
                  setStepIdx(idx);
                  fetchRescue(selectedId, rescue.timeline[idx].time).then(setRescue).catch((err) => setError(err.message));
                }}
                style={{ width: "100%", marginTop: 10 }}
              />
            </div>
          )}

          <div className="paper block3" style={{ marginTop: 16 }}>
            <h3>Suggested Holds ({rescue.holds.length})</h3>
            {!rescue.holds.length ? (
              <p>No internal accounts hold ≥ ₹500 of disputed funds at this timestamp.</p>
            ) : (
              <div style={{ display: "grid", gap: 12 }}>
                {rescue.holds.map((h) => (
                  <div
                    key={h.hold_id}
                    style={{
                      border: "1px solid var(--rule)",
                      borderRadius: 10,
                      padding: 14,
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 12,
                    }}
                  >
                    <div>
                      <strong>{h.account_id}</strong> · {money(h.amount)} · Risk {h.risk}/100
                      {h.looks_genuine && (
                        <span style={{ marginLeft: 8, color: "#9a6700", fontWeight: 700 }}>
                          Looks genuine (merchant/payroll — review before holding)
                        </span>
                      )}
                      <div style={{ fontSize: 13, color: "var(--muted)" }}>
                        Status: <b>{h.status}</b> {h.note ? `· ${h.note}` : ""}
                      </div>
                    </div>
                    <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                      {confirming?.hold_id === h.hold_id ? (
                        <>
                          <input
                            type="text"
                            placeholder="Analyst note"
                            value={note}
                            onChange={(e) => setNote(e.target.value)}
                            style={{ padding: "4px 8px" }}
                          />
                          <button
                            className="solid"
                            onClick={() => handleDecision(h.hold_id, confirming.decision)}
                          >
                            Confirm {confirming.decision}
                          </button>
                          <button className="outline" onClick={() => setConfirming(null)}>
                            Cancel
                          </button>
                        </>
                      ) : (
                        <>
                          <button
                            className="solid"
                            disabled={h.status === "approved"}
                            onClick={() => setConfirming({ hold_id: h.hold_id, decision: "approved" })}
                          >
                            <Check size={15} /> Approve
                          </button>
                          <button
                            className="outline"
                            disabled={h.status === "rejected"}
                            onClick={() => setConfirming({ hold_id: h.hold_id, decision: "rejected" })}
                          >
                            <X size={15} /> Reject
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {rescue.complaint_linked_accounts?.length > 0 && (
            <div className="paper block3" style={{ marginTop: 16 }}>
              <h3>Linked to Complaint ({rescue.complaint_linked_accounts.length} accounts)</h3>
              <p style={{ fontSize: 13, color: "var(--muted)", marginTop: 4 }}>
                Every internal account the disputed funds passed through (including accounts that already sent funds on), kept separate from model alerts.
              </p>
              <div style={{ display: "grid", gap: 10, marginTop: 10 }}>
                {rescue.complaint_linked_accounts.map((a) => (
                  <div
                    key={a.account_id}
                    style={{
                      border: "1px solid var(--rule)",
                      borderRadius: 10,
                      padding: 12,
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 12,
                    }}
                  >
                    <div>
                      <strong>{a.account_id}</strong>{" "}
                      <span style={{ fontSize: 12, padding: "2px 8px", borderRadius: 999, background: "var(--wash)", fontWeight: 600 }}>
                        {a.label}
                      </span>{" "}
                      · Model risk {a.risk_score}/100
                      {a.looks_genuine_merchant && (
                        <span style={{ marginLeft: 8, color: "#9a6700", fontWeight: 700 }}>
                          Likely genuine merchant — marked for review
                        </span>
                      )}
                      <div style={{ fontSize: 13, color: "var(--muted)", marginTop: 4 }}>
                        Received {money(a.disputed_received)} · Disputed balance {money(a.disputed_balance)} · {a.review_status}
                      </div>
                    </div>
                    <div style={{ fontSize: 12, color: "var(--muted)" }}>
                      Max hold: <b>{money(a.max_hold_amount)}</b>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
