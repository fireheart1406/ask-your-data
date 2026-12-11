export type CellValue = string | number | null;
export type Attempt = { sql: string; error: string | null };
export type AskResult = {
  question: string;
  ok: boolean;
  sql: string;
  columns: string[];
  rows: CellValue[][];
  row_count: number;
  truncated: boolean;
  attempts: Attempt[];
  attempt_count: number;
  error: string | null;
  history_id?: string;
};
export type HistoryItem = {
  id: string;
  question: string;
  created_at: string;
};
export type DatasetColumn = { name: string; type: string };
export type Dataset = {
  id: string;
  name: string;
  kind: "shop" | "upload";
  table: string | null;
  rows: number | null;
  columns: DatasetColumn[];
};