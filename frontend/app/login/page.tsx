
"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { hasStoredSession, login } from "@/lib/api-client";
import {
  APP_ROUTES,
  ERROR_MESSAGES,
  LOGIN_REDIRECT,
} from "@/lib/api-constants";

// useSearchParams needs a Suspense boundary during static rendering.
export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();

  // Shown when the dashboard sent the user back because the session ended.
  const sessionExpired =
    searchParams.get(LOGIN_REDIRECT.reasonParam) ===
    LOGIN_REDIRECT.sessionExpired;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  // Already signed in: go straight to the dashboard.
  useEffect(() => {
    if (hasStoredSession()) router.replace(APP_ROUTES.dashboard);
  }, [router]);

  async function handleLogin(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoading(true);
    setMessage("");

    try {
      await login(email, password);
    } catch (err: unknown) {
      setMessage(
        err instanceof Error ? err.message : ERROR_MESSAGES.requestFailed
      );
      setLoading(false);
      return;
    }

    router.push(APP_ROUTES.dashboard);
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-gray-50 p-6">
      <form
        onSubmit={handleLogin}
        className="w-full max-w-md space-y-5 rounded-xl bg-white p-8 shadow"
      >
        <div>
          <h1 className="text-2xl font-bold">
            Dental Receptionist
          </h1>
          <p className="mt-2 text-sm text-gray-600">
            Sign in to your office dashboard
          </p>
        </div>

        <div>
          <label htmlFor="email" className="mb-1 block text-sm font-medium">
            Email address
          </label>
          <input
            id="email"
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg border p-3"
          />
        </div>

        <div>
          <label htmlFor="password" className="mb-1 block text-sm font-medium">
            Password
          </label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg border p-3"
          />
        </div>

        {sessionExpired && !message && (
          <p
            role="status"
            className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800"
          >
            {ERROR_MESSAGES.sessionExpired}
          </p>
        )}

        {message && (
          <p role="alert" className="text-sm text-red-600">
            {message}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-lg bg-blue-700 p-3 font-medium text-white disabled:opacity-50"
        >
          {loading ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </main>
  );
}
