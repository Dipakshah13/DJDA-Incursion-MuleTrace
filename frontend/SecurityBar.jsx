import React, { useEffect, useState } from "react";
import { ShieldCheck, LogIn, LogOut, Eye, CheckCircle2, AlertCircle } from "lucide-react";
import {
  fetchAccounts,
  fetchAuditLog,
  getMe,
  loginUser,
  logoutUser,
  revealAccountPii,
  verifyAuditLog,
} from "./api";

export function SecurityView({ notify }) {
  const [user, setUser] = useState(null);
  const [username, setUsername] = useState("analyst");
  const [password, setPassword] = useState("");
  const [totp, setTotp] = useState("");
  const [error, setError] = useState("");
  const [accounts, setAccounts] = useState([]);
  const [revealed, setRevealed] = useState({});
  const [reason, setReason] = useState("Investigating alerted ring");
  const [auditEntries, setAuditEntries] = useState([]);
  const [verifyRes, setVerifyRes] = useState(null);

  const refresh = async () => {
    const me = await getMe();
    setUser(me);
    fetchAccounts(15).then((d) => setAccounts(d.items || [])).catch(() => {});
    if (me && (me.role === "auditor" || me.role === "supervisor")) {
      fetchAuditLog().then((d) => setAuditEntries(d.entries || [])).catch(() => {});
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const handleLogin = async (e) => {
    e.preventDefault();
    setError("");
    try {
      const u = await loginUser(username, password, totp);
      setUser(u);
      setPassword("");
      setTotp("");
      notify?.(`Signed in as ${u.username} (${u.role})`);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleLogout = async () => {
    await logoutUser();
    setUser(null);
    setAuditEntries([]);
    setVerifyRes(null);
    notify?.("Signed out");
  };

  const handleReveal = async (accId) => {
    setError("");
    try {
      const data = await revealAccountPii(accId, reason);
      setRevealed((prev) => ({ ...prev, [accId]: data }));
      notify?.(`Revealed ${accId}`);
      if (user && (user.role === "auditor" || user.role === "supervisor")) {
        fetchAuditLog().then((d) => setAuditEntries(d.entries || [])).catch(() => {});
      }
    } catch (err) {
      setError(err.message);
    }
  };

  const handleVerify = async () => {
    setError("");
    try {
      setVerifyRes(await verifyAuditLog());
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="wrapper hub">
      <div className="pageTitle between">
        <div>
          <div className="overline">Section 12 · Auth, Masking &amp; HMAC Audit</div>
          <h1>Security &amp; Audit</h1>
        </div>
        {user && (
          <button className="outline" onClick={handleLogout}>
            <LogOut size={15} /> Sign out ({user.username} · {user.role})
          </button>
        )}
      </div>

      {error && (
        <div role="alert" className="invalid" style={{ marginBottom: 16 }}>
          <AlertCircle size={16} /> {error}
        </div>
      )}

      {!user ? (
        <form className="paper block3" onSubmit={handleLogin} style={{ display: "grid", gap: 12, maxWidth: 420 }}>
          <h3>Sign in</h3>
          <label>
            Username
            <input type="text" aria-label="Username" value={username} onChange={(e) => setUsername(e.target.value)} style={{ width: "100%", padding: 8 }} />
          </label>
          <label>
            Password
            <input type="password" aria-label="Password" value={password} onChange={(e) => setPassword(e.target.value)} style={{ width: "100%", padding: 8 }} />
          </label>
          <label>
            TOTP One-Time Code (Supervisor — optional in demo mode)
            <input type="text" aria-label="TOTP Code" value={totp} onChange={(e) => setTotp(e.target.value)} placeholder="Leave blank if DEMO_NO_TOTP=true" style={{ width: "100%", padding: 8 }} />
          </label>
          <button type="submit" className="solid">
            <LogIn size={15} /> Sign in
          </button>

          <div
            style={{
              marginTop: 6,
              padding: "10px 12px",
              borderRadius: 10,
              background: "rgba(45, 212, 191, 0.08)",
              border: "1px solid rgba(45, 212, 191, 0.28)",
              fontSize: 12,
              display: "grid",
              gap: 8,
            }}
          >
            <div style={{ fontWeight: 700, color: "#2dd4bf" }}>
              Demo Credentials (Synthetic Testing)
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
              <span>
                <b>Analyst:</b> <code>analyst</code> / <code>Analyst@2027</code>
              </span>
              <button
                type="button"
                className="outline"
                style={{ padding: "3px 8px", fontSize: 11 }}
                onClick={() => {
                  setUsername("analyst");
                  setPassword("Analyst@2027");
                  setTotp("");
                }}
              >
                Use Analyst
              </button>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
              <span>
                <b>Supervisor:</b> <code>supervisor</code> / <code>Supervisor@2027</code>
              </span>
              <button
                type="button"
                className="outline"
                style={{ padding: "3px 8px", fontSize: 11 }}
                onClick={() => {
                  setUsername("supervisor");
                  setPassword("Supervisor@2027");
                  setTotp("");
                }}
              >
                Use Supervisor
              </button>
            </div>
          </div>
        </form>
      ) : (
        <div style={{ display: "grid", gap: 16 }}>
          <div className="paper block3">
            <div className="between">
              <h3>Masked Accounts ({accounts.length})</h3>
              <input
                type="text"
                aria-label="Reveal reason"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Reason for PII reveal"
                style={{ padding: "6px 10px", minWidth: 260 }}
              />
            </div>
            <div style={{ display: "grid", gap: 8, marginTop: 12 }}>
              {accounts.map((a) => {
                const rev = revealed[a.account_id];
                return (
                  <div key={a.account_id} className="between" style={{ borderBottom: "1px solid var(--rule)", padding: "8px 0" }}>
                    <div>
                      <b>{a.account_id}</b> · {rev ? `${rev.account_holder} (${rev.account_number})` : (a.account_holder || "Masked")}
                    </div>
                    <button className="outline" onClick={() => handleReveal(a.account_id)}>
                      <Eye size={14} /> Reveal
                    </button>
                  </div>
                );
              })}
            </div>
          </div>

          {(user.role === "auditor" || user.role === "supervisor") && (
            <div className="paper block3">
              <div className="between">
                <h3>HMAC Audit Log ({auditEntries.length})</h3>
                <button className="solid" onClick={handleVerify}>
                  <ShieldCheck size={15} /> Verify Chain
                </button>
              </div>
              {verifyRes && (
                <p style={{ marginTop: 8, fontWeight: 700, color: verifyRes.valid ? "#00776f" : "#922447" }}>
                  <CheckCircle2 size={15} />{" "}
                  {verifyRes.valid
                    ? `Chain intact (${verifyRes.entries} entries)`
                    : `Broken at entry ${verifyRes.broken_at}`}
                </p>
              )}
              <div style={{ display: "grid", gap: 6, marginTop: 10, fontSize: 13 }}>
                {auditEntries.slice(0, 12).map((e) => (
                  <div key={e.seq}>
                    #{e.seq} · <b>{e.action}</b> · {e.user_id} → {e.target} ({e.reason || "-"})
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
