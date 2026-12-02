"use client";

import { Suspense, useEffect, useState, useTransition } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { getMe, hasStoredSession, login, setLoginNotice } from "@/lib/api-client";
import {
  APP_ROUTES,
  ERROR_MESSAGES,
  LOGIN_REDIRECT,
} from "@/lib/api-constants";
import { isOfficeAdmin } from "@/lib/role-label";
import type { SessionResponse } from "@/lib/api-types";

// useSearchParams needs a Suspense boundary during static rendering.
export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}

// Simple redraw of the Digital Orbit mark (two crossing orbit rings and a
// sparkle) for the wordmark. Replace with the real logo asset when available.
function OrbitMark() {
  return (
    <svg
      width="30"
      height="30"
      viewBox="0 0 48 48"
      fill="none"
      aria-hidden="true"
    >
      <ellipse
        cx="24"
        cy="24"
        rx="20"
        ry="8"
        stroke="#367EE9"
        strokeWidth="2"
        transform="rotate(-30 24 24)"
      />
      <ellipse
        cx="24"
        cy="24"
        rx="20"
        ry="8"
        stroke="#7159E8"
        strokeWidth="2"
        transform="rotate(30 24 24)"
      />
      <path
        d="M24 15 L26.2 21.8 L33 24 L26.2 26.2 L24 33 L21.8 26.2 L15 24 L21.8 21.8 Z"
        fill="#C2D8FF"
      />
    </svg>
  );
}

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();

  // Shown when the dashboard sent the user back because the session ended.
  const sessionExpired =
    searchParams.get(LOGIN_REDIRECT.reasonParam) ===
    LOGIN_REDIRECT.sessionExpired;

  // Shown when the user was signed out after 15 minutes of inactivity.
  const idleLogout =
    searchParams.get(LOGIN_REDIRECT.reasonParam) === LOGIN_REDIRECT.idle;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  // True while the move to the dashboard is in progress. Using a transition
  // (instead of leaving `loading` set) means it switches itself back off.
  const [navigating, startNavigation] = useTransition();
  const busy = loading || navigating;

  // Already signed in: go straight to the landing page for this role.
  useEffect(() => {
    if (!hasStoredSession()) return;
    let cancelled = false;
    getMe()
      .then((me) => {
        if (!cancelled) {
          router.replace(
            isOfficeAdmin(me.role) ? APP_ROUTES.admin : APP_ROUTES.dashboard
          );
        }
      })
      .catch(() => {
        // Stale session: stay on the sign-in page; the user can sign in again.
      });
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function handleLogin(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setLoading(true);
    setMessage("");

    let session: SessionResponse;
    try {
      session = await login(email, password);
    } catch (err: unknown) {
      setMessage(
        err instanceof Error ? err.message : ERROR_MESSAGES.requestFailed
      );
      setLoading(false);
      return;
    }

    // One-shot notice for the landing page ("calls since your last login").
    // Kept in memory only — never localStorage — and consumed once there.
    setLoginNotice({
      previousLastLoginAt: session.previous_last_login_at ?? null,
      callsSinceLastLogin: session.calls_since_last_login ?? 0,
    });

    // Next keeps this page mounted, hidden, once the user navigates away, and
    // shows it again with its state when they come back to /login (sign out,
    // idle timeout, expired session). Reset the form now, or the next visit
    // opens on a stuck "Signing in..." button with the last user's email and
    // password still filled in.
    setEmail("");
    setPassword("");
    setLoading(false);

    // Office_Admin lands on the admin overview; everyone else on the
    // front-desk dashboard.
    const destination = isOfficeAdmin(session.profile.role)
      ? APP_ROUTES.admin
      : APP_ROUTES.dashboard;
    startNavigation(() => router.push(destination));
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#080F20] p-6">
      {/* Subtle radial glow, as on digitalorbit.ca */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(ellipse 60% 50% at 50% 0%, #0E1A32 0%, #080F20 70%)",
        }}
      />
      <div className="relative z-10 flex w-full max-w-md flex-col items-center gap-6">
        <div className="flex items-center gap-3">
          <OrbitMark />
          <span className="text-sm font-bold tracking-[0.35em] text-white">
            DIGITAL ORBIT
          </span>
        </div>

        <form
          onSubmit={handleLogin}
          aria-label="Sign in"
          className="w-full space-y-5 rounded-xl bg-[#152745] p-8 shadow-xl ring-1 ring-white/10"
        >
          <div>
            <h1 className="text-2xl font-bold text-white">
              Dental Receptionist
            </h1>
            <p className="mt-2 text-sm text-[#9FAFC8]">
              Sign in to your office dashboard
            </p>
          </div>

          <div>
            <label
              htmlFor="email"
              className="mb-1 block text-sm font-medium text-[#E5EDFA]"
            >
              Email address
            </label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-white/15 bg-[#0E1A32] p-3 text-white placeholder:text-[#9FAFC8] outline-none focus:border-[#63A0FF] focus:ring-2 focus:ring-[#63A0FF]/40"
            />
          </div>

          <div>
            <label
              htmlFor="password"
              className="mb-1 block text-sm font-medium text-[#E5EDFA]"
            >
              Password
            </label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-white/15 bg-[#0E1A32] p-3 text-white placeholder:text-[#9FAFC8] outline-none focus:border-[#63A0FF] focus:ring-2 focus:ring-[#63A0FF]/40"
            />
          </div>

          {sessionExpired && !message && (
            <p
              role="status"
              className="rounded-lg bg-amber-400/10 p-3 text-sm text-amber-200 ring-1 ring-amber-400/30"
            >
              {ERROR_MESSAGES.sessionExpired}
            </p>
          )}

          {idleLogout && !message && (
            <p
              role="status"
              className="rounded-lg bg-amber-400/10 p-3 text-sm text-amber-200 ring-1 ring-amber-400/30"
            >
              {ERROR_MESSAGES.idleLogout}
            </p>
          )}

          {message && (
            <p role="alert" className="text-sm text-red-400">
              {message}
            </p>
          )}

          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-lg bg-gradient-to-r from-[#367EE9] to-[#7159E8] p-3 font-medium text-white hover:opacity-90 disabled:opacity-50"
          >
            {busy ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <p className="text-xs text-[#9FAFC8]">Powered by Digital Orbit</p>
      </div>
    </main>
  );
}
