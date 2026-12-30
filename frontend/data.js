export const money = (n) => "₹" + n.toLocaleString("en-IN");
export const cases = [
  [
    "MT-0248",
    50000,
    92,
    86,
    "28 Dec 2026",
    "10:14",
    ["4821", "7294", "3158", "9062", "1847", "6530", "4286", "8910"],
  ],
  [
    "MT-0247",
    120000,
    81,
    72,
    "27 Dec 2026",
    "15:25",
    ["5572", "1135", "4792", "6541", "2798", "3400", "2003", "7460"],
  ],
  [
    "MT-0246",
    25000,
    63,
    91,
    "26 Dec 2026",
    "09:33",
    ["1967", "8104", "6222", "1052", "4520", "7079", "2315", "4108"],
  ],
].map(([id, amount, risk, confidence, date, time, ids], i) => {
  const nodes = ids.map((a, n) => ({
    id: "AC-" + a,
    amount: amount * [1, 0.4, 0.3, 0.3, 0.4, 0.3, 0.3, 1][n],
    role: n === 0 ? "Source" : n === 7 ? "Destination" : "Intermediary",
    n,
  }));
  const txns = Array.from({ length: 9 }, (_, n) => {
    const a = n < 3 ? 0 : n - 2,
      b = n < 6 ? n + 1 : 7;
    const t = [0, 12, 26, 64, 79, 90, 136, 150, 168][n] * (i + 1);
    return {
      id: "TXN-" + (8041 - i * 10 + n),
      from: nodes[a],
      to: nodes[b],
      amount: nodes[n < 6 ? b : a].amount,
      time:
        time.slice(0, 3) +
        (Number(time.slice(3)) + Math.floor(t / 60)) +
        ":" +
        String(t % 60).padStart(2, "0"),
      stage: ["Split", "Hop", "Merge"][Math.floor(n / 3)],
    };
  });
  return {
    id,
    amount,
    risk,
    confidence,
    date,
    time,
    nodes,
    txns,
    duration: ["2m 48s", "5m 36s", "8m 24s"][i],
  };
});
export function exportCase(c) {
  const lines = [
    ["Case", c.id],
    ["Synthetic demonstration", c.date],
    ["Risk out of 100", c.risk],
    ["Confidence percent", c.confidence],
    ["Unique amount traced INR", c.amount],
    [],
    ["Transaction", "Time IST", "From", "To", "Amount INR", "Stage"],
    ...c.txns.map((t) => [t.id, t.time, t.from.id, t.to.id, t.amount, t.stage]),
  ];
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([lines.map((l) => l.join(",")).join("\r\n")], {
      type: "text/csv",
    }),
  );
  link.download = c.id + "-evidence.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
}

cases.forEach((c, i) => {
  c.shared = [
    [1, 2, 3],
    [1, 3],
    [2, 3],
  ][i];
  c.device = "DV-" + [7402, 3814, 2287][i];
  c.beneficiary = "BN-" + [1024, 8702, 1321][i];
  c.nodes.forEach((n, j) => {
    n.device = c.shared.includes(j)
      ? c.device
      : "DV-" + (6125 + 31 * i + 7 * j);
    n.base =
      Math.round(
        (n.amount *
          [0.14, 0.16, 0.23, 0.12, 0.29, 0.19, 0.31, 0.09][j] *
          (1 + i * 0.55)) /
          100,
      ) * 100;
    n.risk = c.risk - [24, 0, 4, 2, 11, 6, 8, 1][j];
    n.related = c.txns.filter((t) => t.from === n || t.to === n);
  });
});
export function report(c) {
  const groups = [
    [
      c.nodes[0].id +
        " sent " +
        money(c.amount) +
        " across three accounts. The largest branch carried " +
        money(c.nodes[1].amount) +
        ".",
      0,
    ],
    [
      "Each recipient forwarded its full share to another account. No funds were retained on these three paths.",
      3,
    ],
    [
      "All three paths converged at " +
        c.nodes[7].id +
        " within " +
        c.duration +
        " of the first transfer.",
      6,
    ],
  ];
  return groups.map(([text, k]) => ({ text, records: c.txns.slice(k, k + 3) }));
}
