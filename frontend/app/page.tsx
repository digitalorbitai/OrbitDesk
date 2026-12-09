import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "orbitDesk — AI Receptionist | Digital Orbit",
  description:
    "orbitDesk answers every call for your business, captures appointment requests and follow-ups, and puts your team in control from one dashboard. Try the live demo.",
};

/*
 * orbitDesk landing — rebuilt in the live digitalorbit.ca homepage design
 * system (WordPress theme assets/css/homepage.css): orbit logo mark +
 * letterspaced wordmark, 84px header, left-aligned editorial hero with
 * oversized kinetic type over orbit rings, numbered section eyebrows
 * ("01 / …"), outline marquee, service-panel cards with big outline
 * numerals, stacked step cards, and the giant outline footer wordmark.
 */

const features = [
  {
    num: "01",
    cat: "Voice & Customer Engagement",
    title: "Answers every call, any time",
    body: "Day, night, weekends and holidays — callers reach a receptionist instead of voicemail, even when your front desk is busy or closed.",
    caps: ["Picks up any time, not just after hours", "No caller left on hold or in voicemail"],
    tag: "ALWAYS ANSWERING",
  },
  {
    num: "02",
    cat: "Requests & Follow-ups",
    title: "Captures what matters",
    body: "Appointment requests, callbacks, reschedules and enquiries are recorded with summaries and action items for your team to confirm.",
    caps: ["Summaries and action items, every call", "Nothing slips through between shifts"],
    tag: "EVERY REQUEST LOGGED",
  },
  {
    num: "03",
    cat: "Built Around You",
    title: "Customized to your business",
    body: "Built around your services, hours and policies — not generic answers. Your team stays in control of every booking decision.",
    caps: ["Your services, hours and policies", "Tentative bookings your team confirms"],
    tag: "YOUR BUSINESS, YOUR RULES",
  },
  {
    num: "04",
    cat: "Mission Control",
    title: "One dashboard",
    body: "Missed calls, summaries, requests and follow-ups in a single view, so your front desk always knows what needs attention.",
    caps: ["Missed calls, summaries and requests", "Approvals and auditing in one place"],
    tag: "MISSION CONTROL",
  },
];

const steps = [
  {
    num: "01",
    when: "Under a minute",
    title: "Tell us about your business",
    body: "Enter your name, business name, email and phone number on the demo page.",
  },
  {
    num: "02",
    when: "Right away",
    title: "Call the demo number",
    body: "The AI receptionist greets callers with your business name — hear exactly what your customers would hear.",
  },
  {
    num: "03",
    when: "On the call",
    title: "Try booking an appointment",
    body: "Ask for a slot and watch the request get captured, just like it would for your front desk.",
  },
];

function LogoMark({ className = "h-[30px] w-[42px]" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 48 34" fill="none" aria-hidden="true">
      <ellipse cx="24" cy="17" rx="22" ry="9.5" transform="rotate(-24 24 17)" stroke="#367EE9" strokeWidth="1.6" />
      <ellipse cx="24" cy="17" rx="22" ry="9.5" transform="rotate(24 24 17)" stroke="#7159E8" strokeWidth="1.6" />
      <path d="M24 10.5 L26.2 14.8 L30.5 17 L26.2 19.2 L24 23.5 L21.8 19.2 L17.5 17 L21.8 14.8 Z" fill="#DCE9FF" />
    </svg>
  );
}

function OrbitRings({ className = "" }: { className?: string }) {
  return (
    <svg className={className} viewBox="-500 -500 1000 1000" fill="none" aria-hidden="true" focusable="false">
      <g transform="rotate(-24)">
        <ellipse rx="440" ry="170" stroke="#7159E8" strokeWidth="1.4" opacity=".85" />
        <circle cx="440" cy="0" r="4.6" fill="#B8CEEF" />
      </g>
      <g transform="rotate(24)">
        <ellipse rx="440" ry="170" stroke="#367EE9" strokeWidth="1.4" opacity=".9" />
        <circle cx="440" cy="0" r="4.6" fill="#8DB8FF" />
      </g>
      <g transform="rotate(-24)">
        <ellipse rx="300" ry="112" stroke="#8DB8FF" strokeWidth="1.1" opacity=".4" />
        <circle cx="300" cy="0" r="3.6" fill="#DCE9FF" />
      </g>
      <g transform="rotate(24)">
        <ellipse rx="300" ry="112" stroke="#8DB8FF" strokeWidth="1.1" opacity=".3" />
        <circle cx="300" cy="0" r="3.6" fill="#B8CEEF" />
      </g>
      <circle r="220" stroke="#8DB8FF" strokeWidth="1" opacity=".14" fill="none" />
      <circle r="480" stroke="#7159E8" strokeWidth="1" opacity=".12" fill="none" />
    </svg>
  );
}

const gradText =
  "bg-[linear-gradient(92deg,#367EE9_5%,#8FA8F5_48%,#7159E8_95%)] bg-clip-text text-transparent";
const eyebrow =
  "flex items-center gap-2.5 text-[12.5px] font-bold uppercase tracking-[0.24em] text-[#B8CEEF]";
const btnPrimary =
  "inline-flex min-h-[56px] items-center gap-2.5 rounded-[10px] bg-[linear-gradient(100deg,#2D6FE0,#6247DC)] px-7 py-[17px] text-base font-bold text-white shadow-[0_12px_34px_rgba(54,126,233,.28)] transition duration-300 hover:scale-[1.04] hover:brightness-110";
const btnGhost =
  "inline-flex min-h-[56px] items-center gap-2.5 px-2.5 py-[17px] text-base font-semibold text-[#8DB8FF] transition duration-300 hover:scale-[1.04] hover:brightness-125";

export default function Home() {
  return (
    <main className="min-h-screen overflow-x-clip bg-[#080F20] font-[Inter,-apple-system,BlinkMacSystemFont,'Segoe_UI',Helvetica,Arial,sans-serif] text-[17px] leading-[1.65] text-[#F1F5FC] antialiased">
      <style>{`
        @keyframes od-marquee { from { transform: translateX(0); } to { transform: translateX(-50%); } }
        .od-mq { animation: od-marquee 46s linear infinite; }
        .od-mq-rev { animation: od-marquee 58s linear infinite reverse; }
        @media (prefers-reduced-motion: reduce) { .od-mq, .od-mq-rev { animation: none; } }
      `}</style>

      {/* Header — homepage: 84px, logo mark + letterspaced wordmark, plain nav, outline pill CTA */}
      <header className="sticky top-0 z-[60] border-b border-[rgba(141,184,255,.09)] bg-[rgba(8,15,32,.96)]">
        <div className="mx-auto flex h-[84px] max-w-[1440px] items-center justify-between gap-6 px-[clamp(20px,3.5vw,48px)]">
          <a href="https://digitalorbit.ca" className="flex min-h-[44px] flex-none items-center gap-3 text-white" aria-label="Digital Orbit — home">
            <LogoMark />
            <span className="whitespace-nowrap text-[15px] font-extrabold tracking-[0.22em]">DIGITAL&nbsp;ORBIT</span>
          </a>
          <nav className="hidden items-center gap-[clamp(18px,2.6vw,38px)] lg:flex" aria-label="Primary">
            <a href="https://digitalorbit.ca" className="inline-flex min-h-[44px] items-center px-0.5 py-2.5 text-[15px] font-medium text-[#F1F5FC] transition hover:text-white hover:brightness-110">Home</a>
            <a href="#what" className="inline-flex min-h-[44px] items-center px-0.5 py-2.5 text-[15px] font-medium text-[#F1F5FC] transition hover:text-white hover:brightness-110">What it does</a>
            <a href="#how" className="inline-flex min-h-[44px] items-center px-0.5 py-2.5 text-[15px] font-medium text-[#F1F5FC] transition hover:text-white hover:brightness-110">How the demo works</a>
            <Link href="/demo" className="inline-flex min-h-[44px] items-center px-0.5 py-2.5 text-[15px] font-medium text-[#F1F5FC] transition hover:text-white hover:brightness-110">Demo</Link>
          </nav>
          <div className="flex flex-none items-center gap-3">
            <Link
              href="/demo"
              className="inline-flex min-h-[46px] items-center gap-[9px] rounded-[10px] bg-[linear-gradient(100deg,#2D6FE0,#6247DC)] px-[22px] py-[11px] text-[15px] font-bold text-white shadow-[0_12px_34px_rgba(54,126,233,.28)] transition hover:scale-[1.04] hover:brightness-110"
            >
              Try the demo <span aria-hidden="true" className="text-sm leading-none">&#8599;</span>
            </Link>
            <Link
              href="/login"
              className="inline-flex min-h-[46px] items-center gap-[9px] rounded-full border border-[rgba(141,184,255,.55)] px-[22px] py-[11px] text-[15px] font-semibold text-white transition hover:border-[#8DB8FF] hover:brightness-125"
            >
              Sign in <span aria-hidden="true" className="text-sm leading-none">&#8599;</span>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero — homepage: left-aligned, oversized type over orbit rings, lower split sub/CTAs, bottom strip */}
      <section
        className="relative flex min-h-[calc(100svh-84px)] items-center overflow-hidden"
        style={{
          background:
            "radial-gradient(1100px 620px at 82% 42%,rgba(54,126,233,.16),rgba(54,126,233,0) 62%),radial-gradient(800px 500px at 8% 90%,rgba(113,89,232,.09),rgba(113,89,232,0) 60%),#080F20",
        }}
      >
        <div aria-hidden className="pointer-events-none absolute inset-0 opacity-40" style={{ background: "radial-gradient(52vw 36vw at 50% 54%,rgba(113,89,232,.30),rgba(54,126,233,.12) 45%,rgba(54,126,233,0) 72%)" }} />
        <OrbitRings className="pointer-events-none absolute left-0 top-[54%] aspect-square w-full -translate-y-1/2 overflow-visible opacity-70" />
        <div className="relative z-[3] mx-auto w-full max-w-[1600px] px-[clamp(20px,4vw,64px)] pb-[clamp(96px,13vh,140px)] pt-[clamp(28px,5vh,56px)]">
          <p className={eyebrow}>
            <span aria-hidden className="h-[7px] w-[7px] flex-none rounded-full bg-[#367EE9] shadow-[0_0_12px_rgba(54,126,233,.9)]" />
            orbitDesk — AI receptionist
          </p>
          <h1 className="mb-[clamp(20px,3.6vh,38px)] mt-[clamp(14px,2.6vh,28px)] text-[clamp(44px,7.4vw,128px)] font-extrabold leading-[0.92] tracking-[-0.055em] text-white">
            <span className="block">Answer every call.</span>
            <span className={`block ${gradText}`}>Capture every opportunity.</span>
          </h1>
          <div className="grid items-end gap-[22px] lg:grid-cols-[minmax(0,1fr)_auto] lg:gap-[clamp(24px,5vw,80px)]">
            <div>
              <p className="mb-3 text-[clamp(18px,1.6vw,22px)] font-medium leading-[1.45]">
                An AI receptionist built around your business.
              </p>
              <p className="max-w-[56ch] text-[clamp(16px,1.3vw,18.5px)] text-[#9FAFC8]">
                orbitDesk picks up calls any time, speaks with your customers in
                your business&apos;s voice, and hands your team clear summaries,
                appointment requests and follow-ups to approve.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-[14px_26px]">
              <Link href="/demo" className={btnPrimary}>
                Try the demo <span aria-hidden="true">&#8599;</span>
              </Link>
              <Link href="/login" className={btnGhost}>
                Sign in <span aria-hidden="true">&#8595;</span>
              </Link>
            </div>
          </div>
        </div>
        <div className="absolute inset-x-0 bottom-0 z-[2] border-t border-[rgba(141,184,255,.09)]">
          <div className="mx-auto flex max-w-[1600px] items-center justify-end gap-4 px-[clamp(20px,4vw,64px)] py-[18px] text-xs font-semibold tracking-[0.26em] text-[#B8CEEF]">
            <span>People first</span>
            <span aria-hidden className="h-px w-[14px] flex-none bg-[#8DB8FF]" />
            <span>Technology with purpose</span>
          </div>
        </div>
      </section>

      {/* Marquee — homepage: giant solid row + outline row, sparkle separators */}
      <section aria-hidden className="overflow-hidden border-b border-[rgba(141,184,255,.09)] bg-[#080F20] py-[clamp(26px,4.5vw,60px)]">
        {[
          { items: ["OrbitSales", "OrbitDesk", "OrbitStudio", "OrbitFlow"], outline: false, cls: "od-mq" },
          { items: ["People first", "Technology with purpose"], outline: true, cls: "od-mq-rev" },
        ].map((row) => (
          <div key={row.items[0]} className={`flex w-max whitespace-nowrap ${row.cls}`}>
            {[0, 1].map((copy) => (
              <div key={copy} className="flex flex-none items-center">
                {[...row.items, ...row.items].map((item, i) => (
                  <span key={`${item}-${i}`} className="flex items-center">
                    <span
                      className="text-[clamp(44px,8.6vw,156px)] font-extrabold leading-[1.1] tracking-[-0.045em]"
                      style={
                        row.outline
                          ? { color: "#080F20", WebkitTextStroke: "3px rgba(141,184,255,.6)" }
                          : { color: "#FFFFFF" }
                      }
                    >
                      {item}
                    </span>
                    <svg className="mx-[clamp(16px,2.6vw,44px)] h-[clamp(20px,3.6vw,58px)] w-[clamp(20px,3.6vw,58px)] flex-none" viewBox="0 0 24 24" aria-hidden="true">
                      <path d="M12 1 L14.5 9.5 L23 12 L14.5 14.5 L12 23 L9.5 14.5 L1 12 L9.5 9.5 Z" fill="#8DB8FF" />
                    </svg>
                  </span>
                ))}
              </div>
            ))}
          </div>
        ))}
      </section>

      {/* 01 — About-style section on --section background */}
      <section id="what" className="overflow-hidden bg-[#0E1A32] py-[clamp(80px,13vh,160px)]">
        <div className="relative mx-auto max-w-[1400px] px-[clamp(20px,4.5vw,56px)]">
          <p className={eyebrow}>01 / What orbitDesk does</p>
          <h2 className="mb-[clamp(36px,7vh,80px)] mt-6 text-[clamp(40px,6.6vw,118px)] font-extrabold leading-[0.98] tracking-[-0.05em] text-white">
            <span className="block">Your front desk,</span>
            <span className={`block ${gradText}`}>always in orbit.</span>
          </h2>
          <p className="max-w-[19em] text-[clamp(30px,5vw,82px)] font-bold leading-[1.08] tracking-[-0.04em] text-white">
            You don&rsquo;t need a bigger team to answer every call.
          </p>
          <div className="mt-[clamp(44px,9vh,110px)] grid gap-[clamp(28px,6vw,110px)] border-t border-[rgba(141,184,255,.16)] pt-[clamp(28px,4.5vh,52px)] md:grid-cols-2">
            <p className="max-w-[44ch] text-[clamp(17px,1.55vw,22px)] leading-[1.6] text-[#9FAFC8]">
              orbitDesk answers in your business&apos;s voice, captures appointment
              requests, callbacks and enquiries, and records a clear summary of
              every call for your team.
            </p>
            <p className="max-w-[44ch] text-[clamp(17px,1.55vw,22px)] leading-[1.6] text-[#9FAFC8]">
              It is customized to your services, hours and policies — not generic
              answers — and your team stays in control of every booking decision.
            </p>
          </div>
        </div>
      </section>

      {/* 02 — Service-panel style features */}
      <section className="bg-[#080F20] pt-[clamp(100px,16vh,190px)]">
        <div className="mx-auto max-w-[1400px] px-[clamp(20px,4.5vw,56px)] pb-[clamp(56px,8vh,96px)]">
          <p className={eyebrow}>02 / Built around how you work</p>
          <h2 className="mb-[clamp(28px,5vh,52px)] mt-6 text-[clamp(44px,7.6vw,132px)] font-extrabold leading-[0.96] tracking-[-0.05em] text-white">
            <span className="block">One receptionist.</span>
            <span className={`block ${gradText}`}>Every call covered.</span>
          </h2>
          <p className="ml-auto max-w-[46ch] text-[clamp(17px,1.5vw,20px)] text-[#9FAFC8]">
            Four connected capabilities, managed from one dashboard.{" "}
            <strong className="font-semibold text-[#F1F5FC]">Start with the demo</strong> and hear it
            answer with your own business name.
          </p>
        </div>
        {features.map((feature, index) => (
          <article
            key={feature.num}
            className="relative overflow-hidden border-t border-[rgba(141,184,255,.09)] py-[clamp(80px,12vh,130px)]"
            style={{
              background:
                index % 2 === 0
                  ? "linear-gradient(180deg,#0A1428,#0B1730)"
                  : "linear-gradient(180deg,#0C1834,#0E1A32)",
            }}
          >
            <span
              aria-hidden
              className="pointer-events-none absolute top-[4%] select-none text-[clamp(150px,34vw,460px)] font-black leading-[0.8] tracking-[-0.06em]"
              style={{
                color: "transparent",
                WebkitTextStroke: "1.5px rgba(141,184,255,.2)",
                ...(index % 2 === 0 ? { right: "-2vw" } : { left: "-2vw" }),
              }}
            >
              {feature.num}
            </span>
            <div className="relative z-[1] mx-auto grid w-full max-w-[1240px] items-center gap-[clamp(36px,5.5vw,96px)] px-[clamp(20px,4.5vw,56px)] lg:grid-cols-2">
              <div className={index % 2 === 1 ? "lg:order-2" : ""}>
                <div className="mb-[34px] flex items-center justify-between">
                  <span className="text-sm font-semibold tracking-[0.14em] text-[#9FAFC8] [font-variant-numeric:tabular-nums]">{feature.num}</span>
                  <span className="flex h-[52px] w-[52px] flex-none items-center justify-center rounded-full border border-[rgba(141,184,255,.4)] text-[#8DB8FF]">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                      <path d="M12 2 L14.2 9.8 L22 12 L14.2 14.2 L12 22 L9.8 14.2 L2 12 L9.8 9.8 Z" fill="#8DB8FF" />
                    </svg>
                  </span>
                </div>
                <p className="mb-3.5 text-[12.5px] font-bold uppercase tracking-[0.24em] text-[#B8CEEF]">{feature.cat}</p>
                <h3 className="mb-[22px] text-[clamp(40px,4.6vw,64px)] font-extrabold leading-[1.04] tracking-[-0.045em] text-white">
                  {feature.title}
                  <span className="text-[#8DB8FF]">.</span>
                </h3>
                <p className="mb-[30px] max-w-[52ch] text-lg text-[#9FAFC8]">{feature.body}</p>
                <ul className="mb-9 list-none p-0">
                  {feature.caps.map((cap) => (
                    <li key={cap} className="flex items-baseline gap-[13px] py-[9px] text-[16.5px] text-[#F1F5FC]">
                      <span aria-hidden className="flex-none translate-y-px text-[15px] font-bold text-[#8DB8FF]">&#10003;</span>
                      {cap}
                    </li>
                  ))}
                </ul>
                <Link href="/demo" className="flex min-h-[44px] items-center justify-between gap-4 border-t border-[rgba(141,184,255,.16)] pt-[22px] text-[15.5px] font-medium text-[#F1F5FC] transition hover:brightness-125">
                  Hear it on the demo
                  <span aria-hidden className="text-[19px] text-[#8DB8FF]">&#8599;</span>
                </Link>
              </div>
              <div className={`hidden items-center justify-center lg:flex ${index % 2 === 1 ? "lg:order-1" : ""}`}>
                <div className="relative flex aspect-[1/1.02] w-full max-w-[520px] items-center justify-center overflow-hidden rounded-[14px] border border-[rgba(141,184,255,.09)] bg-[linear-gradient(160deg,#152745,#162847)]">
                  <div aria-hidden className="pointer-events-none absolute inset-0" style={{ background: "radial-gradient(420px 300px at 50% 42%,rgba(113,89,232,.14),rgba(113,89,232,0) 65%)" }} />
                  <OrbitRings className="relative z-[1] w-[74%] overflow-visible" />
                  <span className="absolute bottom-5 left-[22px] z-[2] text-[11.5px] font-semibold tracking-[0.22em] text-[#9FAFC8]">{feature.tag}</span>
                </div>
              </div>
            </div>
          </article>
        ))}
      </section>

      {/* 03 — How-we-work stacked cards */}
      <section id="how" className="bg-[#080F20] py-[clamp(100px,15vh,170px)]">
        <div className="mx-auto max-w-[1400px] px-[clamp(20px,4.5vw,56px)]">
          <p className={eyebrow}>03 / How the demo works</p>
          <h2 className="mb-[clamp(24px,4vh,44px)] mt-6 text-[clamp(40px,6.6vw,112px)] font-extrabold leading-[0.98] tracking-[-0.05em] text-white">
            <span className="block">From first call</span>
            <span className={`block ${gradText}`}>to captured request.</span>
          </h2>
          <p className="ml-auto max-w-[46ch] text-[clamp(17px,1.5vw,20px)] text-[#9FAFC8]">
            A short, practical demo. You hear exactly what your customers would
            hear — in your business&apos;s name.
          </p>
          <div className="mt-[clamp(40px,7vh,84px)] flex flex-col gap-[clamp(28px,6vh,64px)]">
            {steps.map((step) => (
              <article
                key={step.num}
                className="relative grid items-center gap-[clamp(18px,4vw,72px)] overflow-hidden rounded-[24px] border border-[rgba(141,184,255,.09)] bg-[linear-gradient(165deg,#152745,#101F3C)] p-[clamp(26px,4.2vw,64px)] md:grid-cols-[minmax(0,.9fr)_minmax(0,1.1fr)]"
              >
                <span aria-hidden className="absolute inset-x-0 top-0 h-[3px] bg-[linear-gradient(90deg,#367EE9,#7159E8)]" />
                <div>
                  <span
                    className="block text-[clamp(86px,13vw,220px)] font-black leading-[0.8] tracking-[-0.06em] [font-variant-numeric:tabular-nums]"
                    style={{ color: "#142644", WebkitTextStroke: "3px rgba(141,184,255,.55)" }}
                  >
                    {step.num}
                  </span>
                  <p className="mt-[clamp(14px,2.4vh,26px)] text-[clamp(24px,3.1vw,50px)] font-extrabold leading-[1.05] tracking-[-0.035em] text-white">{step.when}</p>
                </div>
                <div>
                  <h3 className="mb-4 text-[clamp(28px,3.2vw,52px)] font-extrabold leading-[1.04] tracking-[-0.04em] text-white">{step.title}</h3>
                  <p className="max-w-[48ch] text-[clamp(16px,1.25vw,19px)] text-[#9FAFC8]">{step.body}</p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* Contact-style closing CTA */}
      <section
        className="overflow-hidden py-[clamp(110px,18vh,200px)] text-center"
        style={{ background: "radial-gradient(900px 480px at 50% 108%,rgba(113,89,232,.16),rgba(113,89,232,0) 62%),#060B18" }}
      >
        <div className="relative mx-auto max-w-[1500px] px-[clamp(20px,4.5vw,56px)]">
          <p className={`${eyebrow} justify-center`}>04 / Try orbitDesk</p>
          <h2 className="mb-[clamp(22px,4vh,40px)] mt-[26px] text-[clamp(34px,8.2vw,136px)] font-extrabold leading-[0.92] tracking-[-0.055em] text-white">
            <span className="block">Hear it answer</span>
            <span className={`block ${gradText}`}>with your name.</span>
          </h2>
          <p className="mx-auto mb-[clamp(32px,5vh,48px)] max-w-[56ch] text-[clamp(17px,1.4vw,19px)] text-[#9FAFC8]">
            Enter your details, call the demo number, and try booking an
            appointment — takes under a minute to set up.
          </p>
          <Link href="/demo" className={btnPrimary}>
            Try the demo <span aria-hidden="true">&#8599;</span>
          </Link>
          <p className="mt-[26px] text-[15.5px] text-[#9FAFC8]">
            Already a customer?{" "}
            <Link href="/login" className="text-[#8DB8FF] underline underline-offset-[3px]">Sign in</Link>
            {" "}· Part of{" "}
            <a href="https://digitalorbit.ca" className="text-[#8DB8FF] underline underline-offset-[3px]">Digital Orbit</a>
          </p>
        </div>
      </section>

      {/* Footer — homepage: giant outline wordmark + inner row */}
      <footer className="overflow-hidden border-t border-[rgba(141,184,255,.09)] bg-[#060B18] pb-[78px] pt-[clamp(28px,5vh,56px)]">
        <div aria-hidden className="mb-[clamp(18px,3vh,34px)] text-center leading-[0.84]">
          <span
            className="inline-block whitespace-nowrap pb-[.06em] text-[clamp(40px,12.4vw,300px)] font-black leading-[0.9] tracking-[-0.045em]"
            style={{ color: "#060B18", WebkitTextStroke: "3px rgba(141,184,255,.5)" }}
          >
            DIGITAL&nbsp;ORBIT
          </span>
        </div>
        <div className="mx-auto flex max-w-[1500px] flex-wrap items-center justify-between gap-[18px_32px] px-[clamp(20px,4.5vw,56px)]">
          <a href="https://digitalorbit.ca" className="flex min-h-[44px] items-center gap-3 text-white" aria-label="Digital Orbit — home">
            <LogoMark className="h-6 w-[34px]" />
            <span className="whitespace-nowrap text-[13px] font-extrabold tracking-[0.22em]">DIGITAL&nbsp;ORBIT</span>
          </a>
          <p className="text-[14.5px] text-[#9FAFC8]">Your business. In AI orbit.</p>
          <p className="text-sm text-[#9FAFC8]">&copy; 2026 Digital Orbit. All rights reserved.</p>
        </div>
      </footer>
    </main>
  );
}
