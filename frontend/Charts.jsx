import { useMotionPreference } from "./motionPreference";
import React, { useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { money } from "./data";
export default function Charts({ cases, node }) {
  const [period, S] = useState(7);
  const id = React.useId(),
    reduce = useMotionPreference();
  const data = node
    ? Array.from({ length: period }, (_, i) => ({
        label: i === period - 1 ? "Today" : "D−" + (period - 1 - i),
        amount:
          i === period - 1
            ? node.amount
            : Math.round(
                node.base * (1 + 0.18 * Math.cos((period - i) * 2 + node.n)),
              ),
      }))
    : cases
        .slice()
        .reverse()
        .flatMap((c) =>
          c.txns.map((t) => ({
            label: c.date.slice(0, 6) + " · " + t.time,
            amount: t.amount,
          })),
        );
  return (
    <div className="chart3">
      {node && (
        <div className="between">
          <h4>Daily {node.n === 0 ? "outflow" : "inflow"}</h4>
          <select
            aria-label="History period"
            value={period}
            onChange={(e) => S(+e.target.value)}
          >
            <option value={7}>7 days</option>
            <option value={30}>30 days</option>
          </select>
        </div>
      )}
      <ResponsiveContainer width="100%" height={node ? 138 : 189}>
        <AreaChart
          data={data}
          margin={{ top: 12, left: -4, right: 16, bottom: 0 }}
        >
          <defs>
            <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#009d91" stopOpacity={0.42} />
              <stop offset="100%" stopColor="#009d91" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid
            vertical={false}
            stroke="var(--rule)"
            strokeDasharray="3 6"
          />
          <XAxis
            dataKey="label"
            minTickGap={node ? 18 : 40}
            tickFormatter={(s) => (node ? s : s.slice(0, 6))}
            tickLine={false}
            axisLine={false}
            tick={{ fontSize: 12, fill: "var(--muted)" }}
            interval={node ? "preserveStartEnd" : 8}
            padding={{ left: 15, right: 14 }}
          />
          <YAxis
            tickFormatter={(v) => (v >= 1000 ? v / 1000 + "k" : v)}
            width={38}
            tickLine={false}
            axisLine={false}
            tick={{ fontSize: 12, fill: "var(--muted)" }}
          />
          <Tooltip
            contentStyle={{
              background: "var(--card)",
              color: "var(--ink)",
              borderRadius: 10,
              border: "1px solid var(--rule)",
              fontSize: 13,
            }}
            formatter={(v) => [money(v), node ? "Volume" : "Transfer"]}
          />
          <Area
            isAnimationActive={!reduce}
            type="monotone"
            dataKey="amount"
            stroke="#009d91"
            strokeWidth={2.4}
            fill={"url(#" + id + ")"}
            activeDot={{ r: 5 }}
          />
        </AreaChart>
      </ResponsiveContainer>
      {node && <small>Synthetic history · Case day at right</small>}
    </div>
  );
}
