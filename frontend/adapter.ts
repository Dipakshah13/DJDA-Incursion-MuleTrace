import Papa from "papaparse";
export type Transfer = {
  transaction_id: string;
  sender_id: string;
  receiver_id: string;
  amount: number;
  timestamp: string;
};
export interface Dataset {
  title: string;
  rows: Transfer[];
  accounts: string[];
}
export interface TransactionSource {
  load: () => Promise<Dataset>;
}
const fields = [
  "transaction_id",
  "sender_id",
  "receiver_id",
  "amount",
  "timestamp",
] as const;
export function normalize(title: string, input: unknown): Dataset {
  if (!Array.isArray(input) || !input.length)
    throw Error(
      "No transfers found. Use the example file to check your format.",
    );
  if (input.length > 1000)
    throw Error(
      "Preview supports up to 1,000 transfers. Choose a smaller file.",
    );
  const seen = new Set(),
    ids = new Set<string>();
  const rows: Transfer[] = input.map((obj, i) => {
    const error = (s: string) => new Error("Transfer " + (i + 1) + " — " + s);
    if (!obj || typeof obj !== "object")
      throw error("Expected a record with five fields.");
    const rec = obj as Record<string, unknown>;
    const normObj: Record<string, unknown> = {
      ...rec,
      transaction_id: rec.transaction_id ?? rec.txn_id,
      sender_id: rec.sender_id ?? rec.sender_account,
      receiver_id: rec.receiver_id ?? rec.receiver_account,
    };
    for (const k of fields)
      if (
        !["number", "string"].includes(typeof normObj[k]) ||
        !String(normObj[k]).trim()
      )
        throw error("Missing " + k);
    const [transaction_id, sender_id, receiver_id, a, timestamp] = fields.map(
      (k) => String(normObj[k]).trim(),
    );
    if (
      [transaction_id, sender_id, receiver_id].some(
        (s) => !/^\w[\w.-]{0,38}$/.test(s),
      )
    )
      throw error("Use alphanumeric IDs up to 39 characters.");
    if (seen.has(transaction_id)) throw error("Duplicate ID " + transaction_id);
    seen.add(transaction_id);
    if (!/^\d+(\.\d{1,2})?$/.test(a) || !(+a > 0) || +a > 1e11)
      throw error("Enter a positive amount with up to two decimal places.");
    if (
      !/^\d{4}-\d\d-\d\d[T ]\d\d:\d\d/.test(timestamp) ||
      !Number.isFinite(Date.parse(timestamp))
    )
      throw error("Use an ISO timestamp with date and time.");
    ids.add(sender_id);
    ids.add(receiver_id);
    return { transaction_id, sender_id, receiver_id, amount: +a, timestamp };
  });
  return {
    title,
    rows: rows.sort(
      (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp),
    ),
    accounts: [...ids],
  };
}
export class LocalSource implements TransactionSource {
  private file: File;
  constructor(file: File) {
    this.file = file;
  }
  async load() {
    const f = this.file;
    if (f.size > 2e6) throw Error("Choose a file smaller than 2 MB.");
    const text = (await f.text()).replace(/^\uFEFF/, "");
    if (/\.json$/i.test(f.name)) {
      let obj;
      try {
        obj = JSON.parse(text);
      } catch {
        throw Error("Invalid JSON. Provide a list of transfer records.");
      }
      return normalize(f.name, Array.isArray(obj) ? obj : obj?.transactions || []);
    }
    if (!/\.csv$/i.test(f.name)) throw Error("Select a CSV or JSON file.");
    const parsed = Papa.parse(text, {
      header: true,
      skipEmptyLines: "greedy",
      transformHeader: (s) => s.trim(),
    });
    if (parsed.errors.length)
      throw Error("Check CSV format. " + parsed.errors[0].message);
    return normalize(f.name, parsed.data);
  }
}
export const sample =
  fields.join(",") +
  "\n" +
  [
    "T101,A101,A202,12500,2026-12-28T10:02:00+05:30",
    "T102,A101,A303,7500,2026-12-28T10:02:21+05:30",
    "T103,A202,A404,12500,2026-12-28T10:03:11+05:30",
    "T104,A303,A404,7500,2026-12-28T10:03:31+05:30",
  ].join("\n");
