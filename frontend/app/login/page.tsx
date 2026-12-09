"use client";

import { Suspense, useEffect, useState, useTransition } from "react";
import Link from "next/link";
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
    <main className="relative min-h-screen overflow-hidden bg-[#050B1D] text-white">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(ellipse 55% 45% at 18% 0%, rgba(54,126,233,0.18) 0%, transparent 60%), radial-gradient(ellipse 45% 40% at 88% 12%, rgba(113,89,232,0.16) 0%, transparent 60%), linear-gradient(145deg, #08142E 0%, #050B1D 58%, #030716 100%)",
        }}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -left-[18rem] top-[8rem] h-[52rem] w-[52rem] rounded-full border border-[#367EE9]/20"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -left-[8rem] top-[4rem] h-[58rem] w-[58rem] rounded-full border border-[#7159E8]/15"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute left-[34%] top-24 h-2 w-2 rounded-full bg-[#7159E8] shadow-[0_0_24px_8px_rgba(113,89,232,0.45)]"
      />

      <header className="relative z-20 mx-auto flex h-[84px] w-full max-w-[1500px] items-center justify-between px-6 sm:px-10 lg:px-14">
        <Link href="/" className="flex items-center gap-3" aria-label="Digital Orbit orbitDesk home">
          <OrbitMark />
          <span className="text-sm font-bold uppercase tracking-[0.25em] text-[#B8CEEF]">
            Digital Orbit
          </span>
          <span className="text-lg font-semibold text-white">orbitDesk</span>
        </Link>
        <Link
          href="/demo"
          className="rounded-[10px] bg-gradient-to-r from-[#2D6FE0] to-[#6247DC] px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-[#367EE9]/30 transition hover:scale-[1.03] focus:outline-none focus:ring-2 focus:ring-[#8DB8FF]"
        >
          Try the demo ↗
        </Link>
      </header>

      <div className="relative z-10 mx-auto grid min-h-[calc(100vh-84px)] w-full max-w-[1500px] lg:grid-cols-[1.15fr_0.85fr]">
        <section className="relative flex flex-col overflow-hidden px-6 pb-10 pt-8 sm:px-10 lg:px-14 lg:pb-8 lg:pt-12">
          <svg
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 h-full w-full opacity-80"
            viewBox="0 0 800 900"
            preserveAspectRatio="xMidYMid slice"
            fill="none"
          >
            <defs>
              <path id="orbit-path-wide" d="M -120 690 C 120 250, 520 40, 920 300 C 560 610, 120 900, -120 690 Z" />
              <path id="orbit-path-tall" d="M 90 940 C 40 560, 300 80, 700 -80 C 760 360, 520 820, 90 940 Z" />
              <path id="orbit-path-cross" d="M -80 180 C 260 420, 560 620, 900 760 C 580 880, 180 620, -80 180 Z" />
            </defs>
            <use href="#orbit-path-wide" stroke="#367EE9" strokeOpacity="0.18" />
            <use href="#orbit-path-tall" stroke="#7159E8" strokeOpacity="0.14" />
            <use href="#orbit-path-cross" stroke="#8DB8FF" strokeOpacity="0.10" />
            <g className="motion-reduce:hidden">
              <circle r="5" fill="#367EE9" style={{ filter: "drop-shadow(0 0 10px rgba(54,126,233,0.9))" }}>
                <animateMotion dur="26s" begin="-7s" repeatCount="indefinite">
                  <mpath href="#orbit-path-wide" />
                </animateMotion>
              </circle>
              <circle r="3.5" fill="#8DB8FF" style={{ filter: "drop-shadow(0 0 8px rgba(141,184,255,0.9))" }}>
                <animateMotion dur="34s" begin="-19s" repeatCount="indefinite">
                  <mpath href="#orbit-path-wide" />
                </animateMotion>
              </circle>
              <circle r="4.5" fill="#7159E8" style={{ filter: "drop-shadow(0 0 10px rgba(113,89,232,0.9))" }}>
                <animateMotion dur="30s" begin="-13s" repeatCount="indefinite">
                  <mpath href="#orbit-path-tall" />
                </animateMotion>
              </circle>
              <circle r="3" fill="#C2D8FF" style={{ filter: "drop-shadow(0 0 7px rgba(194,216,255,0.85))" }}>
                <animateMotion dur="38s" begin="-25s" repeatCount="indefinite">
                  <mpath href="#orbit-path-cross" />
                </animateMotion>
              </circle>
              <circle r="2.5" fill="#367EE9" style={{ filter: "drop-shadow(0 0 7px rgba(54,126,233,0.85))" }}>
                <animateMotion dur="22s" begin="-3s" repeatCount="indefinite">
                  <mpath href="#orbit-path-cross" />
                </animateMotion>
              </circle>
            </g>
            <g className="hidden motion-reduce:block">
              <circle cx="150" cy="300" r="4" fill="#367EE9" />
              <circle cx="620" cy="210" r="4" fill="#7159E8" />
              <circle cx="520" cy="720" r="3" fill="#8DB8FF" />
            </g>
          </svg>
          <div className="relative z-10 flex items-center gap-3">
            <span className="h-2 w-2 rounded-full bg-[#367EE9]" />
            <p className="text-xs font-semibold uppercase tracking-[0.38em] text-[#B8CEEF]">
              orbitDesk AI receptionist
            </p>
          </div>

          <div className="relative z-10 flex flex-1 flex-col justify-center py-14 lg:py-10">
            <h1 className="max-w-3xl text-5xl font-bold leading-[0.98] tracking-[-0.04em] text-white sm:text-6xl xl:text-7xl">
              Answer every call.
              <span className="block bg-gradient-to-r from-[#367EE9] to-[#7159E8] bg-clip-text text-transparent">
                Capture every opportunity.
              </span>
            </h1>
            <p className="mt-7 max-w-xl text-base leading-7 text-[#B8CEEF] sm:text-lg sm:leading-8">
              orbitDesk answers any time, captures bookings and follow-ups,
              and keeps your team in control of what happens next.
            </p>
            <ul className="mt-9 space-y-3 text-sm text-[#DCE8FA] sm:text-base">
              <li className="flex gap-3">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#367EE9]" />
                Calls answered any time, day or night
              </li>
              <li className="flex gap-3">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#367EE9]" />
                Bookings, messages and follow-ups in one place
              </li>
              <li className="flex gap-3">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#367EE9]" />
                Human approval where it matters
              </li>
            </ul>
          </div>

          <footer className="relative z-10 flex items-center justify-between gap-6 border-t border-white/10 pt-5 text-[11px] uppercase tracking-[0.28em] text-[#8DB8FF]">
            <span className="flex items-center gap-3 normal-case tracking-normal text-[#9FAFC8]">
              <OrbitMark />
              Digital Orbit
            </span>
            <span className="text-right font-semibold">
              Your business. In AI orbit.
            </span>
          </footer>
        </section>

        <section className="flex items-start px-4 pb-10 sm:px-8 lg:items-center lg:px-10 lg:py-10">
          <div className="w-full rounded-3xl bg-[#0B1730]/95 p-6 shadow-2xl ring-1 ring-white/10 sm:p-8">
            <form
              onSubmit={handleLogin}
              aria-label="Sign in"
              className="space-y-5"
            >
              <div>
                <h2 className="text-2xl font-bold text-white">Welcome back</h2>
                <p className="mt-2 text-sm text-[#9FAFC8]">
                  Sign in to your orbitDesk dashboard
                </p>
              </div>

              <div>
                <label
                  htmlFor="email"
                  className="mb-2 block text-sm font-medium text-[#E5EDFA]"
                >
                  Email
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
                  className="w-full rounded-xl border border-white/15 bg-[#071126] px-4 py-3.5 text-white outline-none transition placeholder:text-[#7183A3] focus:border-[#63A0FF] focus:ring-2 focus:ring-[#63A0FF]/40"
                />
              </div>

              <div>
                <label
                  htmlFor="password"
                  className="mb-2 block text-sm font-medium text-[#E5EDFA]"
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
                  className="w-full rounded-xl border border-white/15 bg-[#071126] px-4 py-3.5 text-white outline-none transition placeholder:text-[#7183A3] focus:border-[#63A0FF] focus:ring-2 focus:ring-[#63A0FF]/40"
                />
              </div>

              {sessionExpired && !message && (
                <p
                  role="status"
                  className="rounded-xl bg-amber-400/10 p-3 text-sm text-amber-200 ring-1 ring-amber-400/30"
                >
                  {ERROR_MESSAGES.sessionExpired}
                </p>
              )}

              {idleLogout && !message && (
                <p
                  role="status"
                  className="rounded-xl bg-amber-400/10 p-3 text-sm text-amber-200 ring-1 ring-amber-400/30"
                >
                  {ERROR_MESSAGES.idleLogout}
                </p>
              )}

              {message && (
                <p
                  role="alert"
                  className="rounded-xl bg-red-400/10 p-3 text-sm text-red-200 ring-1 ring-red-400/30"
                >
                  {message}
                </p>
              )}

              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-gradient-to-r from-[#367EE9] to-[#7159E8] px-5 py-3.5 font-semibold text-white shadow-lg shadow-[#367EE9]/25 transition hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-[#8DB8FF] focus:ring-offset-2 focus:ring-offset-[#0B1730] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {busy ? "Signing in..." : "Sign in"}
              </button>
            </form>

            <p className="mt-7 text-center text-xs text-[#9FAFC8]">
              Powered by Digital Orbit
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}
