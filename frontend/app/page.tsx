"use client";
import { useState } from "react";
import ResultView from "@/components/ResultView";
import type { AskResult } from "@/lib/types";
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:5000";
const EXAMPLES = [
  "What is the total revenue for each product category?",
  "Who are the top 5 customers by total spend?",
  "How many orders were placed in each month of 2025?",
  "Which payment method has the highest average order value?",
  "How many customers have never placed an order?",
];
const TABLES = [
  { name: "customers", detail: "name, city, state, signup date" },
  { name: "products", detail: "name, category, price" },
  { name: "orders", detail: "date, status, payment method" },
  { name: "order_items", detail: "quantity and price for each product in an order" },
];
export default function Home() {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AskResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  async function runQuestion(text: string) {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await fetch(`${API_URL}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: trimmed }),
      });
      const data = await response.json();
      if (!response.ok) {
        setError(data.error ?? "Something went wrong. Please try again.");
      } else {
        setResult(data as AskResult);
      }
    } catch {
      setError("Could not reach the server. Check that the backend is running, then try again.");
    } finally {
      setLoading(false);
    }
  }
  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    runQuestion(question);
  }
  function handleExample(text: string) {
    setQuestion(text);
    runQuestion(text);
  }
  return (
    <div className="mx-auto max-w-6xl px-5 pb-24 pt-8 sm:px-8">
      <header>
        <span className="font-display text-2xl font-semibold">Ask Your Data</span>
      </header>
      <div className="mt-14 grid gap-12 lg:grid-cols-[minmax(0,1fr)_260px]">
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
                placeholder="Which category earns the most?"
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
              {EXAMPLES.map((example) => (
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
        <aside className="lg:sticky lg:top-8 lg:self-start">
          <ul className="space-y-5">
            {TABLES.map((table) => (
              <li key={table.name}>
                <p className="font-mono text-sm">{table.name}</p>
                <p className="text-sm text-muted">{table.detail}</p>
              </li>
            ))}
          </ul>
        </aside>
      </div>
    </div>
  );
}