"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { hasStoredSession, login } from "@/lib/api-client";
import {
  APP_ROUTES,
  ERROR_MESSAGES,
  LOGIN_REDIRECT,
} from "@/lib/api-constants";

// Single-stroke line art shared by the brand mark and the illustration.
const LINE = {
  fill: "none",
  stroke: "#0B5F59",
  strokeWidth: 2,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  vectorEffect: "non-scaling-stroke",
} as const;

const LABEL_CLASS =
  "block text-sm font-semibold tracking-[0.01em] text-[#56615F] group-focus-within:text-[#0B5F59] motion-safe:transition-colors";

// Underline-style field. The focus underline thickens with a box-shadow so the
// text never shifts, and the transparent outline stays visible in forced-colours mode.
const INPUT_CLASS =
  "block min-h-[46px] w-full appearance-none rounded-none border-b-2 border-b-[#6B7471] bg-transparent px-0 pt-3 pb-0.5 text-[1.0625rem] text-[#1B2625] caret-[#0B5F59] hover:border-b-[#4A5553] focus-visible:border-b-[#0B5F59] focus-visible:bg-[linear-gradient(to_top,rgba(11,95,89,0.09),rgba(11,95,89,0)_75%)] focus-visible:shadow-[0_2px_0_#0B5F59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-transparent autofill:shadow-[inset_0_0_0_1000px_#FAF8F5] focus-visible:autofill:shadow-[inset_0_0_0_1000px_#FAF8F5,0_2px_0_#0B5F59] autofill:[-webkit-text-fill-color:#1B2625] motion-safe:transition-colors";

const BUTTON_CLASS =
  "mt-2.5 min-h-14 cursor-pointer appearance-none rounded-[4px] border-2 border-transparent bg-[#0B5F59] px-8 py-3.5 text-base font-semibold tracking-[0.02em] text-white [-webkit-tap-highlight-color:transparent] enabled:hover:bg-[#084C47] enabled:active:bg-[#063B37] disabled:cursor-wait disabled:opacity-70 focus-visible:outline-3 focus-visible:outline-offset-[3px] focus-visible:outline-[#0B5F59] motion-safe:transition-colors";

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
    <main className="relative grid min-h-dvh grid-cols-[minmax(0,1fr)] overflow-clip bg-[#FAF8F5] font-[-apple-system,BlinkMacSystemFont,'Segoe_UI',Roboto,Helvetica,Arial,sans-serif] text-base leading-normal text-[#1B2625] antialiased selection:bg-[#CFE3DF] selection:text-[#1B2625] min-[900px]:grid-cols-[repeat(2,minmax(0,1fr))]">
      {/* Small screens: one pale sand circle echoes the illustration. */}
      <span
        aria-hidden="true"
        className="pointer-events-none absolute -top-[168px] -right-[120px] size-[300px] rounded-full bg-[#EADFCC] max-[420px]:-top-[140px] max-[420px]:-right-[100px] max-[420px]:size-[240px] min-[900px]:hidden"
      />

      <section className="relative z-10 flex items-center px-6 pt-[clamp(16px,4vh,40px)] pb-[clamp(20px,5vh,48px)] max-[420px]:px-5 min-[900px]:pt-[clamp(20px,4vh,48px)] min-[900px]:pr-10 min-[900px]:pb-[clamp(20px,4vh,48px)] min-[900px]:pl-[clamp(40px,11vw,220px)]">
        <div className="mx-auto w-full max-w-[380px] min-[900px]:mx-0">
          <p className="mb-[clamp(24px,5vh,60px)] flex items-center gap-2.5 text-[0.9375rem] font-semibold tracking-[0.01em] text-[#1B2625]">
            <svg
              viewBox="0 0 24 24"
              aria-hidden="true"
              focusable="false"
              className="size-[26px] flex-none"
            >
              <path
                {...LINE}
                strokeWidth={1.75}
                d="M12 6.4C10.8 6.4 10.2 4 8 4C5.2 4 3.2 6.2 3.2 9.2C3.2 12 5.2 13.4 5.6 16C5.9 18 6.2 20.6 7.8 20.6C9.6 20.6 9.6 17.2 10.4 15.6C10.8 14.8 13.2 14.8 13.6 15.6C14.4 17.2 14.4 20.6 16.2 20.6C17.8 20.6 18.1 18 18.4 16C18.8 13.4 20.8 12 20.8 9.2C20.8 6.2 18.8 4 16 4C13.8 4 13.2 6.4 12 6.4Z"
              />
            </svg>
            <span>Dental Receptionist</span>
          </p>

          <h1 className="font-[Georgia,'Times_New_Roman',serif] text-[clamp(2.25rem,1.4rem+1.6vw,3rem)] leading-[1.08] font-normal tracking-[-0.015em] text-[#1B2625] [@media(min-width:900px)_and_(max-height:760px)]:text-[2.5rem]">
            Good to see
            <span className="block text-[#0B5F59] italic">you again</span>
          </h1>
          <p className="mt-3 max-w-[30rem] text-[1.0625rem] leading-[1.55] text-pretty text-[#56615F] [@media(min-width:900px)_and_(max-height:760px)]:text-base">
            Your <span className="whitespace-nowrap">after-hours</span> calls,
            summarised, with{" "}
            <span className="whitespace-nowrap">follow-up</span> tasks sorted by
            urgency.
          </p>

          <form
            onSubmit={handleLogin}
            aria-label="Sign in"
            className="mt-[clamp(22px,4vh,40px)] flex flex-col gap-[18px]"
          >
            <div className="group">
              <label htmlFor="email" className={LABEL_CLASS}>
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
                className={INPUT_CLASS}
              />
            </div>

            <div className="group">
              <label htmlFor="password" className={LABEL_CLASS}>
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
                className={INPUT_CLASS}
              />
            </div>

            {sessionExpired && !message && (
              <p
                role="status"
                className="rounded-[2px_4px_4px_2px] border-l-4 border-l-[#B45309] bg-[#FEF3C7] py-[11px] pr-3.5 pl-4 text-sm leading-[1.45] break-words text-[#92400E]"
              >
                {ERROR_MESSAGES.sessionExpired}
              </p>
            )}

            {message && (
              <p
                role="alert"
                className="rounded-[2px_4px_4px_2px] border-l-4 border-l-[#B91C1C] bg-[#FCE8E8] py-[11px] pr-3.5 pl-4 text-sm leading-[1.45] break-words text-[#991B1B]"
              >
                {message}
              </p>
            )}

            <button type="submit" disabled={loading} className={BUTTON_CLASS}>
              {loading ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <p className="mt-5 text-[0.8125rem] leading-snug text-[#56615F]">
            For practice staff only.
          </p>
        </div>
      </section>

      {/* Wide screens: the illustration fills the right half. */}
      <div
        aria-hidden="true"
        className="hidden place-items-center bg-[#F3EEE6] p-10 min-[900px]:grid"
      >
        <svg
          viewBox="-6 12 640 600"
          aria-hidden="true"
          focusable="false"
          className="block h-auto w-[min(100%,640px,85vh)]"
        >
          {/* pale sand circles */}
          <circle cx="300" cy="312" r="222" fill="#EADFCC" />
          <circle cx="76" cy="168" r="30" fill="#E0D2B9" />
          <circle cx="486" cy="522" r="36" fill="#E0D2B9" />

          {/* calendar page: a follow-up with a date */}
          <rect x="44" y="372" width="136" height="128" rx="14" fill="#FFFFFF" />
          <path
            d="M44 410V386A14 14 0 0 1 58 372H166A14 14 0 0 1 180 386V410Z"
            fill="#E0D2B9"
          />
          <rect {...LINE} x="44" y="372" width="136" height="128" rx="14" />
          <path {...LINE} d="M44 410H180M76 358V384M148 358V384" />
          <path {...LINE} d="M88 458L106 476L138 438" />

          {/* speech bubble: a call, summarised */}
          <path
            {...LINE}
            fill="#FFFFFF"
            d="M472 78H558A26 26 0 0 1 584 104V138A26 26 0 0 1 558 164H506C496 176 466 190 436 194C458 184 476 176 484 164H472A26 26 0 0 1 446 138V104A26 26 0 0 1 472 78Z"
          />
          <path {...LINE} d="M472 108H556M472 124H556M472 140H518" />

          {/* tooth: one continuous outline, plus a small highlight */}
          <path
            {...LINE}
            fill="#FFFFFF"
            d="M300 177.4C279.8 177.4 266.9 138.8 239.3 138.8C202.5 138.8 178.6 170.1 178.6 216.1C178.6 256.6 198.8 284.2 201.6 321C204.3 361.4 198.8 413 208 449.8C213.5 473.7 239.3 479.2 248.5 459C257.7 436.9 270.6 401.9 287.1 378C292.6 369.7 307.4 369.7 312.9 378C329.4 401.9 342.3 436.9 351.5 459C360.7 479.2 386.5 473.7 392 449.8C401.2 413 395.7 361.4 398.4 321C401.2 284.2 421.4 256.6 421.4 216.1C421.4 170.1 397.5 138.8 360.7 138.8C333.1 138.8 320.2 177.4 300 177.4Z"
          />
          <path
            {...LINE}
            d="M206.2 230.8C204.3 201.4 217.2 175.6 241.1 164.6"
          />
        </svg>
      </div>
    </main>
  );
}
