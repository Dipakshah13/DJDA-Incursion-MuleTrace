import { report, money } from "./data.js";
export function saveFile(name, body, type = "text/plain") {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([body], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 15000);
}
const xy = [
  [72, 133],
  [218, 49],
  [218, 133],
  [218, 217],
  [450, 49],
  [450, 133],
  [450, 217],
  [598, 133],
];
export function graphSvg(c) {
  const lines = c.txns
    .map((t) => {
      const [x, y] = xy[t.from.n],
        [a, b] = xy[t.to.n];
      return (
        '<path d="M' +
        x +
        " " +
        y +
        " C " +
        (x + (a - x) / 2) +
        " " +
        y +
        " " +
        (a - (a - x) / 2) +
        " " +
        b +
        " " +
        a +
        " " +
        b +
        '" stroke="' +
        (t.stage === "Merge" ? "#922748" : "#00968a") +
        '" fill="none" stroke-width="3"/>'
      );
    })
    .join("");
  const nodes = c.nodes
    .map(
      (n, i) =>
        '<g transform="translate(' +
        xy[i].join(" ") +
        ')"><rect x="-52" y="-25" width="104" height="50" rx="11" fill="' +
        (i === 7 ? "#721c3d" : !i ? "#36423e" : "#006d65") +
        '"/><text y="-3">' +
        n.id +
        '</text><text y="15">' +
        money(n.amount) +
        "</text></g>",
    )
    .join("");
  return (
    '<svg xmlns="http://www.w3.org/2000/svg" width="1340" height="660" viewBox="0 0 670 330"><rect width="670" height="330" fill="#f8f3e8"/><g fill="#321627" font-family="sans-serif" font-size="16" font-weight="bold"><text x="18" y="30">MuleTrace India · ' +
    c.id +
    ' · Money trail</text><text x="18" y="310" font-size="12">Synthetic data · Source to destination, left to right · ' +
    c.date +
    '</text></g><g transform="translate(0 35)" font-family="monospace" font-size="13" text-anchor="middle" fill="#fff">' +
    lines +
    nodes +
    "</g></svg>"
  );
}
export async function createPDF(c) {
  const { jsPDF } = await import("jspdf");
  const doc = new jsPDF({ unit: "pt", format: "a4" });
  const wine = "#721c3d",
    teal = "#006d65",
    ink = "#202522",
    ash = "#64655f",
    beige = "#f7f3ea";
  const line = (x, y, x2, y2, color = "#d7d2c5", w = 1) =>
    doc.setDrawColor(color).setLineWidth(w).line(x, y, x2, y2);
  const box = (x, y, w, h, fill, r = 0) =>
    doc.setFillColor(fill).roundedRect(x, y, w, h, r, r, "F");
  const txt = (s, x, y, size = 10, col = ink, bold = false, align = "left") =>
    doc
      .setTextColor(col)
      .setFont("helvetica", bold ? "bold" : "normal")
      .setFontSize(size)
      .text(String(s).replaceAll("₹", "INR "), x, y, { align });
  box(0, 0, 596, 88, wine);
  txt("MuleTrace India", 36, 35, 17, "#ffffff", true);
  txt("CASE REPORT    /    " + c.id, 36, 64, 10, "#ffe3df");
  txt(c.date + "   |   IST", 559, 36, 11, "#ffffff", true, "right");
  txt("SYNTHETIC DATA", 559, 64, 10, "#ffe3df", false, "right");
  [
    ["Amount traced", money(c.amount)],
    ["Risk score", c.risk + " / 100"],
    ["Evidence confidence", c.confidence + "%"],
  ].forEach(([l, v], i) => {
    box(36 + 178 * i, 108, 166, 62, beige, 6);
    txt(l, 47 + 178 * i, 128, 10, ash);
    txt(v, 47 + 178 * i, 154, 17, i === 1 ? wine : ink, true);
  });
  txt("Reconstructed trail", 36, 202, 15, ink, true);
  const coords = xy.map(([x, y]) => [39 + x * 0.776, 203 + y * 0.6]);
  c.txns.forEach((t) =>
    line(
      ...coords[t.from.n],
      ...coords[t.to.n],
      t.stage === "Merge" ? wine : teal,
      1.4,
    ),
  );
  c.nodes.forEach((n, i) => {
    const [x, y] = coords[i];
    box(x - 38, y - 15, 76, 30, i === 7 ? wine : i ? teal : ink, 5);
    txt(n.id, x, y - 2, 9, "#ffffff", true, "center");
    txt(money(n.amount), x, y + 9, 8, "#ffffff", false, "center");
  });
  report(c).forEach(({ text, records }, i) => {
    let y = 378 + i * 53;
    txt(["SPLIT", "HOP", "MERGE"][i], 36, y, 9, teal, true);
    txt(
      records.map((r) => r.id).join("   /   "),
      559,
      y,
      9,
      ash,
      false,
      "right",
    );
    doc.setFont("helvetica", "normal").setFontSize(10);
    doc.text(
      doc.splitTextToSize(text.replaceAll("₹", "INR "), 514),
      36,
      y + 15,
    );
    line(36, y + 34, 559, y + 34);
  });
  txt("Source records", 36, 537, 14, ink, true);
  [
    ["Transfer", "Time (IST)", "Sender", "Receiver", "Amount (INR)"],
    ...c.txns.map((t) => [
      t.id,
      t.time,
      t.from.id,
      t.to.id,
      t.amount.toLocaleString("en-IN"),
    ]),
  ].forEach((r, i) => {
    let y = 560 + i * 21;
    if (!(i % 2)) box(36, y - 12, 523, 21, beige);
    r.forEach((v, j) =>
      txt(
        v,
        [43, 155, 264, 379, 550][j],
        y + 2,
        9,
        i ? ink : teal,
        !i,
        j === 4 ? "right" : "left",
      ),
    );
  });
  line(36, 777, 559, 777);
  txt(
    "Investigator review required. Scores and account identities are illustrative.",
    36,
    799,
    10,
    ash,
  );
  txt("01 / 01", 559, 799, 10, ink, true, "right");
  return doc;
}
