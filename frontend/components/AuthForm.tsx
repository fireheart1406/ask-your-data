"use client";
import { useState } from "react";
import { supabase } from "@/lib/supabase";
export default function AuthForm() {
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    const { data, error } =
      mode === "signup"
        ? await supabase.auth.signUp({ email, password })
        : await supabase.auth.signInWithPassword({ email, password });
    if (error) {
      setMessage(error.message);
    } else if (mode === "signup" && !data.session) {
      setMessage("Account created. Confirm your email, then sign in.");
    }
    setBusy(false);
  }
  const inputClass =
    "w-full rounded-lg bg-white px-4 py-3 outline-none ring-2 ring-transparent transition-shadow focus:ring-accent/40";
  return (
    <div className="mx-auto max-w-sm">
      <h1 className="font-display text-4xl">
        {mode === "signin" ? "Sign in" : "Create an account"}
      </h1>
      <form onSubmit={handleSubmit} className="mt-8 space-y-3">
        <label htmlFor="email" className="sr-only">
          Email
        </label>
        <input
          id="email"
          type="email"
          required
          autoComplete="email"
          placeholder="Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className={inputClass}
        />
        <label htmlFor="password" className="sr-only">
          Password
        </label>
        <input
          id="password"
          type="password"
          required
          minLength={6}
          autoComplete={mode === "signin" ? "current-password" : "new-password"}
          placeholder="Password (at least 6 characters)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className={inputClass}
        />
        {message && (
          <p role="alert" className="text-sm text-bad">
            {message}
          </p>
        )}
        <button
          type="submit"
          disabled={busy}
          className="w-full rounded-lg bg-accent px-6 py-3 font-medium text-white transition-colors hover:bg-[#1c33b5] disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy ? "Please wait…" : mode === "signin" ? "Sign in" : "Create account"}
        </button>
      </form>
      <button
        type="button"
        onClick={() => {
          setMode(mode === "signin" ? "signup" : "signin");
          setMessage(null);
        }}
        className="mt-5 text-sm text-muted transition-colors hover:text-ink"
      >
        {mode === "signin" ? "Create an account" : "I already have an account"}
      </button>
    </div>
  );
}