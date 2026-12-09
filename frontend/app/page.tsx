import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "orbitDesk — AI Receptionist | Digital Orbit",
  description:
    "orbitDesk answers every call for your business, captures appointment requests and follow-ups, and puts your team in control from one dashboard. Try the live demo.",
};

const features = [
  {
    title: "Answers every call, any time",
    body: "Day, night, weekends and holidays — callers reach a receptionist instead of voicemail, even when your front desk is busy or closed.",
  },
  {
    title: "Captures what matters",
    body: "Appointment requests, callbacks, reschedules and enquiries are recorded with summaries and action items for your team to confirm.",
  },
  {
    title: "Customized to your business",
    body: "Built around your services, hours and policies — not generic answers. Your team stays in control of every booking decision.",
  },
  {
    title: "One dashboard",
    body: "Missed calls, summaries, requests and follow-ups in a single view, so nothing slips through between shifts.",
  },
];

const steps = [
  {
    title: "Tell us about your business",
    body: "Enter your name, business name, email and phone number on the demo page.",
  },
  {
    title: "Call the demo number",
    body: "The AI receptionist greets callers with your business name — hear exactly what your customers would hear.",
  },
  {
    title: "Try booking an appointment",
    body: "Ask for a slot and watch the request get captured, just like it would for your front desk.",
  },
];

export default function Home() {
  return (
    <main className="min-h-screen bg-[#080F20] text-[#F1F5FC]">
      {/* Header */}
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-6">
        <div className="flex items-baseline gap-3">
          <span className="text-sm font-bold tracking-[0.25em] text-[#B8CEEF]">
            DIGITAL ORBIT
          </span>
          <span className="text-lg font-semibold">orbitDesk</span>
        </div>
        <nav className="flex items-center gap-5 text-sm">
          <a
            href="https://digitalorbit.ca"
            className="text-[#9FAFC8] transition hover:text-[#F1F5FC]"
          >
            digitalorbit.ca
          </a>
          <Link
            href="/login"
            className="rounded-full border border-[#367EE9]/60 px-4 py-2 font-medium text-[#8DB8FF] transition hover:bg-[#0E1A32]"
          >
            Sign in
          </Link>
        </nav>
      </header>

      {/* Hero */}
      <section className="relative overflow-hidden">
        <div
          aria-hidden
          className="pointer-events-none absolute -top-40 left-1/2 h-96 w-[42rem] -translate-x-1/2 rounded-full bg-gradient-to-r from-[#367EE9]/25 to-[#7159E8]/25 blur-3xl"
        />
        <div className="relative mx-auto w-full max-w-6xl px-6 pb-20 pt-14 text-center sm:pt-20">
          <p className="text-xs font-semibold uppercase tracking-[0.3em] text-[#B8CEEF]">
            AI receptionist for small &amp; medium businesses
          </p>
          <h1 className="mx-auto mt-6 max-w-3xl text-4xl font-bold leading-tight sm:text-6xl">
            Answer every call.{" "}
            <span className="bg-gradient-to-r from-[#367EE9] to-[#7159E8] bg-clip-text text-transparent">
              Capture every opportunity.
            </span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-[#9FAFC8] sm:text-lg">
            orbitDesk picks up calls any time, speaks with your customers in
            your business&apos;s voice, and hands your team clear summaries,
            appointment requests and follow-ups to approve.
          </p>
          <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
            <Link
              href="/demo"
              className="rounded-full bg-gradient-to-r from-[#367EE9] to-[#7159E8] px-8 py-3.5 text-base font-semibold text-white shadow-lg shadow-[#367EE9]/30 transition hover:scale-[1.03]"
            >
              Try the demo
            </Link>
            <Link
              href="/login"
              className="rounded-full border border-[#9FAFC8]/40 px-8 py-3.5 text-base font-medium text-[#F1F5FC] transition hover:bg-[#0E1A32]"
            >
              Sign in
            </Link>
          </div>
          <p className="mt-5 text-sm text-[#9FAFC8]">
            Hear it answer with your own business name — takes under a minute
            to set up.
          </p>
        </div>
      </section>

      {/* Features */}
      <section className="bg-[#0E1A32]">
        <div className="mx-auto w-full max-w-6xl px-6 py-16">
          <h2 className="text-center text-2xl font-bold sm:text-3xl">
            Built around how you work
          </h2>
          <div className="mt-10 grid gap-5 sm:grid-cols-2">
            {features.map((feature) => (
              <article
                key={feature.title}
                className="rounded-2xl border border-white/5 bg-[#152745] p-6"
              >
                <span
                  aria-hidden
                  className="mb-4 block h-2 w-2 rounded-full bg-gradient-to-r from-[#367EE9] to-[#7159E8]"
                />
                <h3 className="text-lg font-semibold">{feature.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[#9FAFC8]">
                  {feature.body}
                </p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* How the demo works */}
      <section className="mx-auto w-full max-w-6xl px-6 py-16">
        <h2 className="text-center text-2xl font-bold sm:text-3xl">
          Try it in three steps
        </h2>
        <ol className="mt-10 grid gap-5 sm:grid-cols-3">
          {steps.map((step, index) => (
            <li
              key={step.title}
              className="rounded-2xl border border-white/5 bg-[#0E1A32] p-6"
            >
              <span className="text-sm font-bold text-[#8DB8FF]">
                Step {index + 1}
              </span>
              <h3 className="mt-2 text-lg font-semibold">{step.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-[#9FAFC8]">
                {step.body}
              </p>
            </li>
          ))}
        </ol>
        <div className="mt-12 text-center">
          <Link
            href="/demo"
            className="inline-block rounded-full bg-gradient-to-r from-[#367EE9] to-[#7159E8] px-8 py-3.5 text-base font-semibold text-white shadow-lg shadow-[#7159E8]/30 transition hover:scale-[1.03]"
          >
            Try the demo
          </Link>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/5 bg-[#0E1A32]">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-8 text-sm text-[#9FAFC8]">
          <span className="font-semibold tracking-[0.2em] text-[#B8CEEF]">
            YOUR BUSINESS. IN AI ORBIT.
          </span>
          <span>
            orbitDesk by{" "}
            <a
              href="https://digitalorbit.ca"
              className="text-[#8DB8FF] transition hover:text-[#F1F5FC]"
            >
              Digital Orbit
            </a>{" "}
            · Orangeville / Brampton
          </span>
        </div>
      </footer>
    </main>
  );
}
