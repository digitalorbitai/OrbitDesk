"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { logout } from "@/lib/api-client";
import { LOGIN_URL_IDLE } from "@/lib/api-constants";

// Idle logout: 30 minutes with no user input signs the user out, with a
// warning at 29 minutes. Mounted on the authenticated pages (/dashboard and
// /admin) only — never on /login. Do NOT use the Supabase Auth "Inactivity
// timeout" setting for this: it is measured from the last token refresh
// (which the dashboard's background refresh keeps moving) and it signs the
// user out with no warning.
export const IDLE_TIMEOUT_MS = 30 * 60 * 1000;
export const WARNING_AT_MS = 29 * 60 * 1000;

// Input events that count as activity. Background API calls and the silent
// token refresh do NOT reset the timer — the point is the person is not there.
// A tab in the background receives no input events, so it will time out.
// That is intended (shared front-desk computer).
const ACTIVITY_EVENTS = [
  "mousedown",
  "mousemove",
  "keydown",
  "touchstart",
  "scroll",
  "wheel",
] as const;

export function useIdleLogout() {
  const router = useRouter();
  const [showWarning, setShowWarning] = useState(false);
  const warningTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const logoutTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  // Set when the timers are armed (in the effect below), never while rendering:
  // with cacheComponents on, reading the clock during the static prerender
  // fails the production build.
  const lastActivity = useRef<number>(0);
  const signedOut = useRef(false);

  const clearTimers = useCallback(() => {
    if (warningTimer.current) clearTimeout(warningTimer.current);
    if (logoutTimer.current) clearTimeout(logoutTimer.current);
    warningTimer.current = null;
    logoutTimer.current = null;
  }, []);

  const signOut = useCallback(async () => {
    if (signedOut.current) return;
    signedOut.current = true;
    clearTimers();
    // logout() clears local storage even if the request fails.
    await logout();
    router.replace(LOGIN_URL_IDLE);
  }, [clearTimers, router]);

  const armTimers = useCallback(() => {
    clearTimers();
    setShowWarning(false);
    warningTimer.current = setTimeout(
      () => setShowWarning(true),
      WARNING_AT_MS
    );
    logoutTimer.current = setTimeout(() => void signOut(), IDLE_TIMEOUT_MS);
  }, [clearTimers, signOut]);

  const resetTimer = useCallback(() => {
    // mousemove/scroll fire constantly; re-arming at most once a second is
    // plenty and keeps the timer churn down.
    const now = Date.now();
    if (now - lastActivity.current < 1000) return;
    lastActivity.current = now;
    armTimers();
  }, [armTimers]);

  const staySignedIn = useCallback(() => {
    lastActivity.current = Date.now();
    armTimers();
  }, [armTimers]);

  useEffect(() => {
    lastActivity.current = Date.now();
    armTimers();
    for (const event of ACTIVITY_EVENTS) {
      window.addEventListener(event, resetTimer, { passive: true });
    }
    return () => {
      clearTimers();
      for (const event of ACTIVITY_EVENTS) {
        window.removeEventListener(event, resetTimer);
      }
    };
  }, [armTimers, clearTimers, resetTimer]);

  return { showWarning, staySignedIn };
}

export function IdleLogoutWarning({
  onStaySignedIn,
}: {
  onStaySignedIn: () => void;
}) {
  return (
    <div
      role="alertdialog"
      aria-modal="true"
      aria-label="Inactivity warning"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="w-full max-w-sm rounded-md border border-[#E6DFD3] bg-white p-6 shadow-xl">
        <h2 className="text-lg font-semibold text-[#1B2625]">Still there?</h2>
        <p className="mt-2 text-sm text-[#56615F]">
          You&apos;ll be signed out in 1 minute due to inactivity.
        </p>
        <button
          onClick={onStaySignedIn}
          autoFocus
          className="mt-5 w-full rounded-[4px] bg-[#0B5F59] px-4 py-2 text-sm font-medium text-white hover:bg-[#084C47] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0B5F59]"
        >
          Stay signed in
        </button>
      </div>
    </div>
  );
}
