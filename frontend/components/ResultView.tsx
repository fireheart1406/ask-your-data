"use client";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AskResult, CellValue } from "@/lib/types";
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const PLAIN_NUMBER = /year|month|day|id$/i;
const TIME_LIKE = /month|year|date|day|week/i;
const CHECKS = [
  "One SELECT statement, nothing that changes data",
  "Only the selected dataset can be read",
  "Runs as a read-only database user",
  "5-second time limit and 500-row cap",
];
function asNumber(value: CellValue): number | null {
  return typeof value === "number" ? value : null;
}
function humanize(column: string): string {
  const text = column.replace(/_/g, " ").trim();
  return text.charAt(0).toUpperCase() + text.slice(1);
}
function formatNumber(value: number, column = ""): string {
  if (PLAIN_NUMBER.test(column)) return String(value);
  return value.toLocaleString("en-US", { maximumFractionDigits: 2 });
}
function formatCell(value: CellValue, column: string): string {
  if (value === null) return "–";
  return typeof value === "number" ? formatNumber(value, column) : value;
}
function compact(value: number): string {
  return new Intl.NumberFormat("en-US", {
    notation: "compact",
    maximumFractionDigits: 1,
  }).format(value);
}
type ChartPoint = { label: string; value: number };
type ChartSpec = { kind: "bar" | "line"; points: ChartPoint[]; xName: string; yName: string };
function buildChart(result: AskResult): ChartSpec | null {
  const { columns, rows } = result;
  if (columns.length < 2 || rows.length < 2 || rows.length > 24) return null;
  const valueIndex = columns.findIndex(
    (_, i) => i > 0 && rows.every((row) => typeof row[i] === "number")
  );
  if (valueIndex === -1) return null;
  const xName = columns[0];
  const timeLike = TIME_LIKE.test(xName);
  const ordered = [...rows];
  if (timeLike) {
    ordered.sort((a, b) => {
      const an = asNumber(a[0]);
      const bn = asNumber(b[0]);
      if (an !== null && bn !== null) return an - bn;
      return String(a[0]).localeCompare(String(b[0]));
    });
  }
  const monthNumbers =
    /month/i.test(xName) &&
    ordered.every((row) => {
      const n = asNumber(row[0]);
      return n !== null && n >= 1 && n <= 12;
    });
  const points = ordered.map((row) => {
    const n = asNumber(row[0]);
    return {
      label: monthNumbers && n !== null ? MONTHS[n - 1] : String(row[0]),
      value: row[valueIndex] as number,
    };
  });
  return { kind: timeLike ? "line" : "bar", points, xName, yName: columns[valueIndex] };
}
function Chart({ spec }: { spec: ChartSpec }) {
  const max = Math.max(...spec.points.map((p) => p.value));
  const tick = { fill: "#5b6b7b", fontSize: 12 };
  const name = humanize(spec.yName);
  const margin = { top: 8, right: 16, bottom: 0, left: 0 };
  return (
    <div className="h-72 w-full">
      <ResponsiveContainer width="100%" height="100%">
        {spec.kind === "line" ? (
          <LineChart data={spec.points} margin={margin}>
            <CartesianGrid stroke="#d9e1e8" vertical={false} />
            <XAxis dataKey="label" tick={tick} tickLine={false} axisLine={{ stroke: "#d9e1e8" }} />
            <YAxis tickFormatter={(v) => compact(Number(v))} tick={tick} tickLine={false} axisLine={false} width={56} />
            <Tooltip formatter={(v) => formatNumber(Number(v))} />
            <Line type="monotone" dataKey="value" name={name} stroke="#2540d9" strokeWidth={2.5} dot={{ r: 3, fill: "#2540d9" }} />
          </LineChart>
        ) : (
          <BarChart data={spec.points} margin={margin}>
            <CartesianGrid stroke="#d9e1e8" vertical={false} />
            <XAxis dataKey="label" tick={tick} tickLine={false} axisLine={{ stroke: "#d9e1e8" }} />
            <YAxis tickFormatter={(v) => compact(Number(v))} tick={tick} tickLine={false} axisLine={false} width={56} />
            <Tooltip formatter={(v) => formatNumber(Number(v))} cursor={{ fill: "#f2f5f7" }} />
            <Bar dataKey="value" name={name} radius={[4, 4, 0, 0]}>
              {spec.points.map((point, index) => (
                <Cell key={index} fill={point.value === max ? "#2540d9" : "#a9b8f5"} />
              ))}
            </Bar>
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}
function CheckIcon() {
  return (
    <svg viewBox="0 0 16 16" aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-good">
      <path d="M3 8.5l3 3 7-7" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
export default function ResultView({ result }: { result: AskResult }) {
  const [copied, setCopied] = useState(false);
  const chart = result.ok ? buildChart(result) : null;
  const isSingle = result.ok && result.rows.length === 1 && result.columns.length === 1;
  const numericColumns = result.columns.map(
    (_, i) => result.rows.length > 0 && result.rows.every((row) => typeof row[i] === "number")
  );
  let highlight: string | null = null;
  if (chart && chart.kind === "bar" && chart.points.length >= 3) {
    const sorted = [...chart.points].sort((a, b) => b.value - a.value);
    const top = sorted[0];
    const bottom = sorted[sorted.length - 1];
    highlight = `Highest: ${top.label} (${formatNumber(top.value)}). Lowest: ${bottom.label} (${formatNumber(bottom.value)}).`;
  }
  async function copySql() {
    try {
      await navigator.clipboard.writeText(result.sql);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
    }
  }
  const sqlBlock = (
    <div>
      <div className="flex items-center justify-between">
        <h3 className="font-display text-xl">How this was calculated</h3>
        <button type="button" onClick={copySql} className="rounded px-2 py-1 text-sm text-muted hover:text-ink">
          {copied ? "Copied" : "Copy SQL"}
        </button>
      </div>
      <div className="mt-3 grid gap-4 lg:grid-cols-[minmax(0,1fr)_250px]">
        <pre className="whitespace-pre-wrap break-words rounded-lg bg-code p-4 font-mono text-[13px] leading-relaxed text-slate-100">
          {result.sql}
        </pre>
        {result.ok && (
          <ul className="space-y-2 text-sm">
            {CHECKS.map((check) => (
              <li key={check} className="flex gap-2">
                <CheckIcon />
                <span>{check}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
  return (
    <section aria-live="polite" className="mt-12">
      <h2 className="font-display text-2xl leading-snug sm:text-3xl">{result.question}</h2>
      {result.ok && result.attempt_count > 1 && (
        <p className="mt-4 rounded-md border border-warn/30 bg-amber-50 px-3 py-2 text-sm text-warn">
          The first query failed, so the AI rewrote it. This answer took {result.attempt_count} tries.
        </p>
      )}
      {result.ok ? (
        <div className="mt-6 space-y-8">
          {isSingle ? (
            <div className="rounded-lg border border-line bg-white px-6 py-8">
              <p className="font-display text-6xl leading-none text-accent">
                {formatCell(result.rows[0][0], result.columns[0])}
              </p>
              <p className="mt-3 text-muted">{humanize(result.columns[0])}</p>
            </div>
          ) : (
            <>
              {chart && (
                <div className="rounded-lg border border-line bg-white p-4 sm:p-6">
                  <Chart spec={chart} />
                  {highlight && <p className="mt-3 text-sm text-muted">{highlight}</p>}
                </div>
              )}
              <div>
                <div className="overflow-x-auto rounded-lg border border-line bg-white">
                  <table className="min-w-full text-left text-sm">
                    <thead className="bg-paper">
                      <tr>
                        {result.columns.map((column, i) => (
                          <th key={column} className={`px-4 py-2.5 font-medium text-muted ${numericColumns[i] ? "text-right" : ""}`}>
                            {humanize(column)}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {result.rows.map((row, rowIndex) => (
                        <tr key={rowIndex} className="border-t border-line">
                          {row.map((cell, cellIndex) => (
                            <td key={cellIndex} className={`px-4 py-2.5 ${numericColumns[cellIndex] ? "text-right tabular-nums" : ""}`}>
                              {formatCell(cell, result.columns[cellIndex])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-2 text-sm text-muted">
                  {result.row_count} {result.row_count === 1 ? "row" : "rows"}
                  {result.truncated ? ", showing the first 500" : ""}
                </p>
              </div>
            </>
          )}
          {sqlBlock}
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          <div className="rounded-lg border border-bad/30 bg-red-50 p-4 text-bad">
            <p className="font-medium">The query could not be completed.</p>
            <p className="mt-1 text-sm">
              It failed after {result.attempt_count} tries. Try rephrasing, or name the columns you care about.
            </p>
            {result.error && <p className="mt-2 break-words font-mono text-xs">{result.error}</p>}
          </div>
          {sqlBlock}
        </div>
      )}
    </section>
  );
}