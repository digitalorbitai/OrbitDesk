# Dental AI Receptionist: product information for marketing

**Status:** draft for marketing, Legal and Compliance review. Written in Canadian English.
**Brand assumed:** Digital Orbit (the sign-in page says "Powered by Digital Orbit"). Confirm the brand and the product name before anything is published.
**Roadmap:** end-to-end booking, answers about the business and per-clinic customization are planned, not built. They are in section 12 and kept out of the live-feature copy in sections 5 and 10.
**Any small business:** section 15 is the non-dental version (dedicated number, forward your calls, works with or without a CRM) used by the A3 poster.
**Companion files:** the ad images are in `docs/marketing/ads/`. The existing outreach emails are in `docs/marketing/`; this sheet keeps the same persona ("Ashley") and the same 7-day pilot offer.

Everything below describes what the product does today, taken from the code and the README. Anything the code does not prove is marked **[confirm]** or **[supply]**. Do not invent numbers: no minutes saved, no missed-call percentages, no clinic names or testimonials.

---

## 1. The short version

**One-line description**
Dental AI Receptionist answers your clinic's calls when your team can't, then turns each call into a clear, prioritized follow-up on your front desk's dashboard.

**Tagline options**
- Never miss a patient call.
- Every call answered. Every follow-up tracked.
- Your front desk, covered.
- Answers when your team can't.

**Elevator pitch (about 50 words)**
Phones ring while your team is with patients, after closing and on weekends. Ashley, an AI voice receptionist, picks up every call, records who called and why, and writes a plain-language summary. Each call that needs action becomes a follow-up task, urgent ones first, so your team starts the day knowing exactly who to call back.

---

## 2. The problem

- Dental front desks are busy in the chair-side moments when patients call. Calls roll to voicemail, and some callers never leave a message or ring a competitor instead. **[supply: a sourced statistic if you want one]**
- Messages that do get taken end up on sticky notes, in inboxes and in someone's memory. Nobody can see what is outstanding, or who last touched it.
- A toothache and a "can I move my cleaning?" arrive in the same pile, with the same urgency.

## 3. What it is

Two parts that work together:

1. **The AI receptionist (Ashley).** A voice assistant that answers incoming calls, collects the caller's name, the patient's name, the reason for the call and any preferred appointment date and time, and records the call.
2. **The staff dashboard.** A secure web app where the front desk sees every call, a summary of each, and a to-do list of follow-ups, ranked by priority. An office admin gets an overview of the whole practice.

## 4. How it works

1. **A patient calls.** Ashley answers, whatever the time, and says up front that she is an AI **[confirm against the live call script]**.
2. **The call is summarized.** When the call ends, the details and a short summary arrive in your dashboard.
3. **Your team follows up.** Calls that need action become tasks, with the most urgent at the top. Staff work them from To-Do to In Progress to Complete, and the dashboard records who changed what.

## 5. Features and what they mean for the clinic

| Feature (built today) | Benefit to say in the ad |
|---|---|
| Answers incoming calls and captures caller, patient, reason and preferred appointment date and time | No call goes unanswered; your team gets the details without playing phone tag |
| Plain-language summary of every call | Read a call in seconds instead of listening to a recording |
| Full call transcript on the call details (calls where the caller consented) | Check exactly what was said before you call back |
| Automatic follow-up tasks for calls that need action | Nothing slips between a call and a callback |
| Priority levels: Urgent, High, Medium, Low | Emergencies and toothaches rise to the top of the list |
| Priority updates by itself as the appointment date gets closer | A task due tomorrow is never buried under one due next week |
| Closed-day awareness (closed on Sunday today; set by us, not yet by the clinic) | Follow-ups due after a closed day move up on the last open day |
| Status tracking: To-Do, In Progress, Complete | The whole team can see what is done and what is waiting |
| "Modified by" and a status history on every task | A clear answer to "who handled this, and when?" |
| Reporting periods: last 24 hours, week, month or custom dates | Review a quiet weekend or a busy month in one click |
| "Calls since you last signed in" notice, with follow-up and emergency counts | Start each shift knowing what came in overnight |
| Two roles: front desk and office admin | The front desk works the list; the admin sees the whole practice |
| Names written in Devanagari are saved in Latin letters, with the original kept | Staff can read every name, and the original spelling is still on file |
| Follow-up tasks only for calls where the caller consented | Consent is respected by default |

**Staff stay in charge.** Priority is decision support. Staff confirm every appointment and decide whether and how to contact a patient.

## 6. Who it is for

- **Primary buyer:** the dentist-owner or practice manager of an independent or small-group dental clinic.
- **Daily user:** the front-desk team (works the follow-up list).
- **Admin user:** the office manager (overview and reporting).
- **Best fit:** clinics that lose calls at lunch, during procedures, after hours and on weekends. **[supply: target regions and clinic sizes]**

## 7. Why it is different

- **It does not stop at the call.** Most answering tools leave you a voicemail or a transcript. This one produces a ranked to-do list with an audit trail.
- **Built around a dental front desk.** Urgent dental wording (for example toothache, swelling, broken tooth) raises priority, and priority follows the appointment date.
- **Simple for the team.** One list, three statuses, no training deck.
- **Pilot first.** Seven days of real calls before any commitment (see the existing outreach email). **[confirm the offer terms]**

## 8. Trust and privacy points (wording for Legal and the DPO to approve)

- Staff sign in; access depends on their role; the database enforces row-level security.
- Signed-out automatically after 15 minutes of inactivity, with a one-minute warning.
- Name conversion runs inside the product's own backend; names are not sent to a separate transliteration service.
- Call data is personal data and can include health information. **Do not claim compliance with PHIPA, PIPEDA, GDPR, HIPAA or any other regime in an ad.** Check hosting location, retention and lawful basis with Legal and the DPO before using any privacy claim.

## 9. Proof points to collect before launch

| Needed | Status |
|---|---|
| Pilot clinic quote and permission to use it | **[supply]** |
| Calls answered and follow-ups completed during a pilot | **[supply]** |
| Average time to first callback, before and after | **[supply]** |
| Third-party statistic on missed dental calls (with source) | **[supply]** |

Nothing in this sheet or the ads uses a number from these rows.

---

## 10. Ad copy

### Headlines (pick one per ad)
1. Never miss a patient call.
2. Every call answered. Every follow-up tracked.
3. Your front desk can't answer every call. Ashley can.
4. From missed call to tracked follow-up.
5. Urgent calls first. Nothing slips.

### Primary text

**Short (about 125 characters)**
Phones ring while your team is with patients. Ashley answers, summarizes, and puts urgent follow-ups first on your dashboard.

**Medium**
Your front desk can't be everywhere. Ashley, an AI receptionist, answers every call, writes a clear summary and adds a follow-up to your team's dashboard, with urgent calls at the top. Your staff confirm the appointments and make every decision. Give her 7 days.

**Long (LinkedIn or email)**
Picture tonight: a patient with a toothache calls at 6:42 PM, and someone asks about new patients at 7:15. Both go to voicemail.

Ashley is an AI voice receptionist for dental clinics. She answers while your team is with patients, after closing and on weekends. Every call is summarized, every follow-up lands on one dashboard, and the urgent ones rise to the top. The priority updates on its own as the appointment date gets closer. Your team stays in charge: they confirm appointments and decide who to call back.

Try her for 7 days and watch every call land in your dashboard.

### Calls to action
- Start your 7-day pilot
- Book a demo
- Pick up my first call (matches the existing email)

### Search ad (Google, limits: headline 30 characters, description 90)
| Headlines | Descriptions |
|---|---|
| Never Miss a Patient Call | Ashley answers every call, writes a summary and adds a follow-up to your dashboard. |
| AI Receptionist for Dentists | Urgent calls are flagged first. Your team keeps full control of every follow-up. |
| Answers When Your Team Can't | Give her 7 days. Watch every call land in your dashboard. |
| Every Call Becomes a Task | |
| Urgent Calls Flagged First | |

### Image alt text
"A phone call received at 6:42 PM and answered by an AI receptionist turns into an urgent follow-up task on a dental clinic's dashboard. Headline: Never miss a patient call."

---

## 11. Questions buyers will ask

**Does it replace my front desk?** No. It covers calls your team can't take. Staff confirm appointments and decide every follow-up.

**Can it book appointments?** Today it collects the request and the preferred date and time, and your team confirms. There is no link to an appointment system yet. Booking end to end is planned (section 12).

**Can it answer questions about my clinic?** Not as a feature yet. Answering questions about hours, services and policies from content you approve is planned (section 12). Until then, anything beyond taking the details becomes a follow-up for your team.

**Can I set it up my way?** Not yet by the clinic itself. Today we set the clinic's hours, services and tone for the pilot. Clinic-controlled customization is planned (section 12).

**What happens with an emergency?** Emergency and urgent-procedure calls are flagged and ranked first. The wording of the live emergency script, and any advice to call 911, needs clinical sign-off before it appears in an ad. **[confirm]**

**Will callers know it is an AI?** The existing outreach copy says she announces it up front. **[confirm against the live call script]**

**Who can see patient information?** Signed-in staff with a role. Retention, storage location and lawful basis are for your Legal team and DPO to confirm.

**What if a caller speaks another language?** The existing outreach copy says she speaks the caller's language. **[confirm which languages are live]** The dashboard already handles names written in Devanagari.

---

## 12. Roadmap: where the product is going, and what not to promise yet

**Direction.** Grow from "answers calls and gives staff a follow-up list" into an **AI front desk** that books appointments end to end, answers questions about the business, and is tailored to each clinic. None of this is built yet. Use it for positioning and "coming soon" teasers, never as a live feature in an ad.

**Positioning once these exist:** *An AI front desk that knows your clinic.* Today's message (answer, summarize, prioritize) stays true and becomes the first of four things she does.

### The three extensions

| Pillar | What a patient and a clinic would get | What it needs (not built) | Open questions |
|---|---|---|---|
| **Booking end to end** | The caller asks for a time; the assistant offers real open slots, books, confirms by text or email, and handles reschedules and cancellations. Optional reminders. | A link to the clinic's scheduling system; patient lookup and identity check; appointment types and lengths; confirmation messages | Which scheduling systems **[supply]**; consent for texts and emails (Legal); emergencies go to staff, not straight into a slot; who is accountable for a booking made by the assistant |
| **Answers about the business** | Hours, location and parking, services offered, new-patient policy, insurance and payment options, how to prepare for a visit | A clinic-approved knowledge base that staff can edit; a rule that anything unknown, or any clinical question, becomes a follow-up task for staff | Clinic signs off every answer; no clinical or diagnostic advice; any statement about fees needs approval |
| **Customization per clinic** | The assistant's name, greeting, voice and tone, languages, opening hours and closed days, services, what counts as urgent, who is alerted, when to hand over to a person, and the clinic's branding | A settings screen for the office admin (today the closed days and priority rules are set in the code, by us); per-clinic configuration; later, multi-clinic accounts | Which settings a clinic changes itself and which we set; who approves changes to urgent-call rules |

**Sequence and dates:** **[supply from Product]**. Do not publish dates unless Product has committed to them.

### Message map: what may be said, and when

| Message | Status | Use in ads |
|---|---|---|
| Answers calls, summarizes, builds a prioritized follow-up list, audit trail | Built | Yes (pilot) |
| Collects appointment requests for staff to confirm | Built | Yes |
| Books, reschedules and cancels end to end | Planned | Teaser only, labelled "coming soon" |
| Answers questions about your clinic | Planned | Teaser only, labelled "coming soon" |
| Set up your way (voice, greeting, hours, rules) | Planned | Teaser only, labelled "coming soon" |

### Teaser copy (roadmap; Legal to review before any paid use)

- **Headline:** An AI front desk that knows your clinic.
- **Headline:** Answers questions. Books appointments. Sounds like your clinic.
- **Primary text:** Today Ashley answers your calls and gives your team a prioritized follow-up list. Next, she learns to book appointments end to end, answer questions about your clinic, and work the way you do. Ask about early access. **[confirm an early-access list exists before using this line]**
- **Do not:** show screens that do not exist, state dates, or word a teaser so a reader would think the feature is live today. Misleading claims about a product's abilities are a Legal and advertising-standards question.

### Guardrails for the extended product

- **Disclose the AI** at the start of every call, as today.
- **Keep a person in the loop for care decisions.** Whether a caller is urgent, and whether a slot is suitable, supports staff and does not replace them. Staff can review and change any booking.
- **Never answer clinical questions.** The assistant hands them to staff.
- **Only say what the clinic has approved.** Business answers come from content the clinic wrote and signed off.

### Not built yet: do not promise

- Booking, rescheduling and cancelling by the assistant, and any link to an appointment system
- Answering questions about the business
- Clinic-controlled customization, and multi-clinic accounts
- Urgent-call alerts by email, text or Slack
- Live refresh (new calls appear without reloading the page)
- Call recording playback
- Task assignment to a named staff member
- Exports (CSV) and trend reports
- Staff invitations and self-service password reset

The product has been tested against a local database, not yet against real call traffic on a hosted database. Position it as a pilot.

---

## 13. Claims checklist before publishing

| Claim in copy | Where it comes from | Owner to confirm |
|---|---|---|
| "Answers every call" | The product design and existing outreach email; not load-tested | Product |
| "Says up front she's an AI" | Existing outreach email | Product, Legal |
| "Speaks the caller's language" | Existing outreach email | Product |
| "Emergencies to 911" | Existing outreach email; leave out of ads until confirmed | Clinical lead, Legal |
| "Give her 7 days" pilot terms | Existing outreach email | Commercial |
| Privacy and security points | Code and README | Legal, DPO |
| Ad image and sample call text | Illustrative, not a real patient or clinic | Marketing |
| "Books appointments end to end" | Roadmap only, not built | Product, Legal |
| "Answers questions about your clinic" | Roadmap only, not built | Product, Clinical lead |
| "Set up your way" / customized to the clinic | Roadmap only; closed days and priority rules are set in the code today | Product |
| "Works for any small business" (poster) | Built and tuned for dental today; other industries need adapting (section 15) | Product |
| "Dedicated number, forward your calls" (poster) | Product description; number provisioning is not verified in the repo | Product |
| "Works with or without a CRM, nothing to install" (poster) | Works on its own today; no CRM integration exists, so "with a CRM" means alongside it. Web dashboard; setup done by us for the pilot | Product |
| "Books appointments in your system" (poster, step 3) | Roadmap only: no appointment-system link exists yet (section 12) | Product, Legal |
| "One dashboard to action every call: call transcripts, summaries, follow-up list, reports" (poster) | Built. Transcripts show only for calls where the caller consented. Reports today are the charts by hour or day, status counts and the overdue list in the office admin overview | Product, Legal |
| Poster contact details (digitalorbit.ca, +1 (437) 770-1300, +1 (647) 532-0033) | Supplied by the product owner; no QR code. Confirm both lines are monitored | Marketing |

## 14. Boilerplate (27 words)

Dental AI Receptionist answers a clinic's calls when the team can't, summarizes each one, and gives the front desk a prioritized follow-up list. Powered by Digital Orbit.

---

## 15. Version for any small business (works with or without a CRM)

The poster `docs/marketing/ads/poster-small-business-A3` uses this version. It is not dental-specific.

**Positioning.** An AI receptionist for small businesses. You get a dedicated phone number, forward your calls to it, and Ashley takes care of the rest. Ready out of the box, and it works whether or not you have a CRM: a business without one gets a simple call log and to-do list, and a business with one can use Ashley alongside it. Nothing to install.

**Targets.** Massage centres, clinics, law offices, real estate, cake shops, and similar businesses: salons, studios, repair shops, trades. The category emails in `docs/marketing/by-category/` already cover health clinics, professional services, salons and beauty, home services, auto shops, fitness studios, and restaurants and retail.

**Why they need it.** The person who answers the phone is usually the person doing the work: mid-treatment, in a meeting, at a viewing, hands in the dough. Calls go to voicemail, and the details end up in notes, chat apps or memory. With no CRM, nothing tracks who called and what is still outstanding.

**How setup works (as described by Product)**
1. We set up a dedicated number with the business's hours, services and tone.
2. The owner forwards their existing number to it using the phone's call forwarding. Customers keep dialling the number they already know.
3. Ashley answers, takes the details and sends a summary. The owner works the to-do list in the dashboard.

**Sample calls (illustrative, as on the poster)**

| Business | Sample call | Task type |
|---|---|---|
| Massage centre | Wants a 60-minute massage on Saturday morning | Appointment request |
| Clinic | Needs to be seen today. Pain is getting worse | Urgent callback |
| Law office | New enquiry about a lease. Would like a callback | New enquiry |
| Real estate | Would like to view the two-bedroom on Sunday | Viewing request |
| Cake shop | Birthday cake for 12 people, needed by Friday | Order enquiry |

**Headline options**
- Forward your calls. Ashley handles the rest.
- Never miss a customer call.
- Your phone, answered.
- An AI receptionist, ready out of the box.
- Works with or without a CRM.

**Image alt text.** "Poster: Forward your calls. Ashley handles the rest. An AI receptionist with a dedicated phone number, for small businesses, working with or without a CRM. Three steps: get your dedicated number, forward your calls to it, and Ashley takes care of the rest, including booking appointments in your system. A strip below lists the dashboard: call transcripts, summaries, a follow-up list and reports. Sample calls for a massage centre, clinic, law office, real estate agent and cake shop."

**What is true today for businesses other than dental (check before launch)**
- **Built and tuned for dental.** Screens and wording say "patient", the urgent-priority keywords are dental, the app serves one practice per deployment, and the closed day (Sunday) is set in the code. Other industries need adapting. This is the customization item in section 12.
- **"Works with or without a CRM" means it runs on its own, or alongside one.** Today it is a call log and a to-do list. It has no contact records, notes, or link to a CRM, calendar or booking system, so nothing syncs into a customer's CRM yet. Do not say it "integrates with" or "replaces" a CRM.
- **Poster step 3 says she books appointments in your system.** That is planned, not built: today she collects the request and your team confirms, and there is no link to a calendar or booking system (section 12). Fine for a pilot conversation where booking is on the roadmap; otherwise label it "coming soon" or keep it off printed material until it works.
- **Dedicated number and forwarding** depend on the phone provider: which countries and area codes, the cost, and how forwarding works on each carrier. **[supply]**
- **Nothing to install** is true of the dashboard (a web page). Setup is done by us for the pilot, not by self-service sign-up. **[confirm]**
- **Recording and AI disclosure.** Calls are answered, recorded and summarized by AI. Rules on disclosure and consent differ by province and country. Legal to confirm.
- **Law offices and clinics hear confidential information** (client confidences, health information). Do not claim compliance or confidentiality protections in the poster or in outreach. Legal and the DPO decide the wording.

**Boilerplate (35 words).** Ashley is an AI receptionist for small businesses. Forward your calls to a dedicated number and she answers, takes the details and sends you a clear summary and a to-do list. Powered by Digital Orbit.
