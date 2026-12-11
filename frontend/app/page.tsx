"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import AuthForm from "@/components/AuthForm";
import ResultView from "@/components/ResultView";
import { supabase } from "@/lib/supabase";
import type { AskResult, Dataset, HistoryItem } from "@/lib/types";
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:5000";
const MAX_UPLOAD_MB = 5;
const SHOP_EXAMPLES = [
  "What is the total revenue for each product category?",
  "Who are the top 5 customers by total spend?",
  "How many orders were placed in each month of 2025?",
  "Which payment method has the highest average order value?",
  "How many customers have never placed an order?",
];
const UPLOAD_EXAMPLES = ["How many rows are there?", "Show 10 rows as a sample"];
const SHOP_TABLES = [
  { name: "customers", detail: "name, city, state, signup date" },
  { name: "products", detail: "name, category, price" },
  { name: "orders", detail: "date, status, payment method" },
  { name: "order_items", detail: "quantity and price for each product in an order" },
];
const SHOP_DATASET: Dataset = {
  id: "shop",
  name: "Sample shop",
  kind: "shop",
  table: null,
  rows: null,
  columns: [],
};
export default function Home() {
  const [session, setSession] = useState<Session | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AskResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedId, setSelectedId] = useState("shop");
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setAuthReady(true);
    });
    const { data: listener } = supabase.auth.onAuthStateChange((_event, newSession) => {
      setSession(newSession);
    });
    return () => listener.subscription.unsubscribe();
  }, []);
  const authedFetch = useCallback(
    async (path: string, init: { method?: string; body?: string | FormData } = {}) => {
      const { data } = await supabase.auth.getSession();
      const headers: Record<string, string> = {
        Authorization: `Bearer ${data.session?.access_token ?? ""}`,
      };
      if (typeof init.body === "string") headers["Content-Type"] = "application/json";
      return fetch(`${API_URL}${path}`, {
        method: init.method ?? "GET",
        body: init.body,
        headers,
      });
    },
    []
  );
  const loadHistory = useCallback(async () => {
    try {
      const response = await authedFetch("/history");
      if (!response.ok) return;
      const data = await response.json();
      setHistory(data.items ?? []);
    } catch {
    }
  }, [authedFetch]);
  const loadDatasets = useCallback(async () => {
    try {
      const response = await authedFetch("/datasets");
      if (!response.ok) return;
      const data = await response.json();
      setDatasets(data.datasets ?? []);
    } catch {
    }
  }, [authedFetch]);
  useEffect(() => {
    if (session) {
      loadHistory();
      loadDatasets();
    }
  }, [session, loadHistory, loadDatasets]);
  const allDatasets = datasets.length > 0 ? datasets : [SHOP_DATASET];
  const selected = allDatasets.find((d) => d.id === selectedId) ?? allDatasets[0];
  const examples = selected.kind === "shop" ? SHOP_EXAMPLES : UPLOAD_EXAMPLES;
  async function runQuestion(text: string) {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await authedFetch("/ask", {
        method: "POST",
        body: JSON.stringify({ question: trimmed, dataset_id: selected.id }),
      });
      const data = await response.json();

      if (response.status === 401) {
        await supabase.auth.signOut();
        return;
      }
      if (!response.ok) {
        setError(data.error ?? "Something went wrong. Please try again.");
      } else {
        setResult(data as AskResult);
        loadHistory();
      }
    } catch {
      setError("Could not reach the server. Check that the backend is running, then try again.");
    } finally {
      setLoading(false);
    }
  }
  async function openHistory(id: string) {
    if (loading) return;
    setError(null);
    try {
      const response = await authedFetch(`/history/${id}`);
      const data = await response.json();
      if (!response.ok) {
        setError(data.error ?? "Could not open that answer.");
        return;
      }
      setQuestion(data.question);
      setResult(data.result as AskResult);
    } catch {
      setError("Could not reach the server. Check that the backend is running, then try again.");
    }
  }
  function selectDataset(id: string) {
    if (id === selectedId) return;
    setSelectedId(id);
    setResult(null);
    setError(null);
    setQuestion("");
  }
  async function handleUpload(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setUploadError("Please choose a .csv file.");
      return;
    }
    if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
      setUploadError(`That file is larger than ${MAX_UPLOAD_MB} MB.`);
      return;
    }
    setUploading(true);
    setUploadError(null);
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await authedFetch("/datasets", { method: "POST", body: form });
      const data = await response.json();
      if (!response.ok) {
        setUploadError(data.error ?? "Upload failed. Please try again.");
      } else {
        await loadDatasets();
        setSelectedId(data.id);
        setResult(null);
        setError(null);
        setQuestion("");
      }
    } catch {
      setUploadError("Could not reach the server. Check that the backend is running.");
    } finally {
      setUploading(false);
    }
  }
  async function removeDataset(id: string) {
    try {
      const response = await authedFetch(`/datasets/${id}`, { method: "DELETE" });
      if (response.ok) {
        if (selectedId === id) {
          setSelectedId("shop");
          setResult(null);
          setQuestion("");
        }
        await loadDatasets();
      }
    } catch {
    }
  }
  async function handleSignOut() {
    await supabase.auth.signOut();
    setResult(null);
    setHistory([]);
    setDatasets([]);
    setSelectedId("shop");
    setQuestion("");
    setError(null);
    setUploadError(null);
  }
  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    runQuestion(question);
  }
  function handleExample(text: string) {
    setQuestion(text);
    runQuestion(text);
  }
  if (!authReady) return <div className="min-h-screen" />;
  return (
    <div className="mx-auto max-w-6xl px-5 pb-24 pt-8 sm:px-8">
      <header className="flex items-center justify-between">
        <span className="font-display text-2xl font-semibold">Ask Your Data</span>
        {session && (
          <button
            type="button"
            onClick={handleSignOut}
            className="text-sm text-muted transition-colors hover:text-ink"
          >
            Sign out
          </button>
        )}
      </header>
      {!session ? (
        <div className="mt-20">
          <AuthForm />
        </div>
      ) : (
        <div className="mt-14 grid gap-12 lg:grid-cols-[minmax(0,1fr)_280px]">
          <main>
            <h1 className="font-display text-4xl leading-tight sm:text-5xl">
              Ask the data a question
            </h1>
            <form onSubmit={handleSubmit} className="mt-8">
              <label htmlFor="question" className="sr-only">
                Your question
              </label>
              <div className="flex flex-col gap-2 rounded-xl bg-white p-2 ring-2 ring-transparent transition-shadow focus-within:ring-accent/40 sm:flex-row sm:items-center">
                <input
                  id="question"
                  type="text"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder={
                    selected.kind === "shop" ? "Which category earns the most?" : "Ask about your data"
                  }
                  maxLength={500}
                  autoComplete="off"
                  className="min-w-0 flex-1 bg-transparent px-3 py-3 font-display text-xl outline-none placeholder:text-muted/60"
                />
                <button
                  type="submit"
                  disabled={loading || !question.trim()}
                  className="rounded-lg bg-accent px-6 py-3 font-medium text-white transition-colors hover:bg-[#1c33b5] disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {loading ? "Working…" : "Ask"}
                </button>
              </div>
            </form>
            {!result && !loading && !error && (
              <ul className="mt-8 space-y-1">
                {examples.map((example) => (
                  <li key={example}>
                    <button
                      type="button"
                      onClick={() => handleExample(example)}
                      className="-mx-3 w-[calc(100%+1.5rem)] rounded-md px-3 py-2 text-left font-display text-lg text-ink/80 transition-colors hover:bg-white hover:text-accent"
                    >
                      {example}
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {loading && (
              <div className="mt-12" role="status">
                <p className="text-muted">Writing the query…</p>
                <div className="mt-4 space-y-3">
                  <div className="h-4 w-2/3 animate-pulse rounded bg-white motion-reduce:animate-none" />
                  <div className="h-40 w-full animate-pulse rounded-xl bg-white motion-reduce:animate-none" />
                </div>
              </div>
            )}
            {error && (
              <div className="mt-10 rounded-xl bg-red-50 p-4 text-bad" role="alert">
                {error}
              </div>
            )}
            {result && <ResultView result={result} />}
          </main>
          <aside className="space-y-10 lg:self-start">
            <div>
              <h2 className="font-display text-lg">Data</h2>
              <ul className="mt-3 space-y-1">
                {allDatasets.map((dataset) => (
                  <li key={dataset.id} className="flex items-center gap-2">
                    <button
                      type="button"
                      aria-pressed={dataset.id === selected.id}
                      onClick={() => selectDataset(dataset.id)}
                      className={`min-w-0 flex-1 truncate rounded-md px-2 py-1.5 text-left text-sm transition-colors hover:bg-white ${
                        dataset.id === selected.id ? "bg-white font-medium text-accent" : "text-ink/80"
                      }`}
                    >
                      {dataset.name}
                    </button>
                    {dataset.kind === "upload" && (
                      <button
                        type="button"
                        onClick={() => removeDataset(dataset.id)}
                        aria-label={`Remove ${dataset.name}`}
                        className="rounded px-1 text-xs text-muted transition-colors hover:text-bad"
                      >
                        Remove
                      </button>
                    )}
                  </li>
                ))}
              </ul>
              <input
                ref={fileInput}
                type="file"
                accept=".csv,text/csv"
                onChange={handleUpload}
                className="hidden"
              />
              <button
                type="button"
                onClick={() => fileInput.current?.click()}
                disabled={uploading}
                className="mt-3 px-2 text-sm text-accent transition-colors hover:text-[#1c33b5] disabled:opacity-50"
              >
                {uploading ? "Uploading…" : "Upload a CSV"}
              </button>
              {uploadError && (
                <p role="alert" className="mt-2 px-2 text-sm text-bad">
                  {uploadError}
                </p>
              )}
            </div>
            {selected.kind === "shop" ? (
              <ul className="space-y-5">
                {SHOP_TABLES.map((table) => (
                  <li key={table.name}>
                    <p className="font-mono text-sm">{table.name}</p>
                    <p className="text-sm text-muted">{table.detail}</p>
                  </li>
                ))}
              </ul>
            ) : (
              <div>
                <p className="font-mono text-sm">{selected.table}</p>
                <p className="text-sm text-muted">{selected.rows?.toLocaleString("en-US")} rows</p>
                <ul className="mt-3 space-y-1">
                  {selected.columns.map((column) => (
                    <li key={column.name} className="text-sm text-muted">
                      <span className="font-mono text-ink/80">{column.name}</span> {column.type}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {history.length > 0 && (
              <div>
                <h2 className="font-display text-lg">Recent questions</h2>
                <ul className="mt-3 space-y-1">
                  {history.slice(0, 8).map((item) => (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => openHistory(item.id)}
                        className="-mx-2 w-[calc(100%+1rem)] rounded-md px-2 py-1.5 text-left text-sm text-ink/80 transition-colors hover:bg-white hover:text-accent"
                      >
                        <span className="line-clamp-2">{item.question}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}