# Digital Orbit homepage: final page and motion concepts

Prepared 02-12-2026. **Status: Concept C has been chosen and built out as the final page, `digital-orbit-homepage.html`.** Concepts A and B stay in the folder as the review record. Updated 03-12-2026: Mission Control added under each product, and the FAQs replaced with the wording Digital Orbit supplied. Updated 05-12-2026: OrbitSales now has a product description about automating the sales flow.

This is a hand-over prototype, not deployed anywhere. Nothing here is connected to the live site, and analytics stay switched off until a Google Analytics ID is added (see the go-live checklist).

## What this is

The brief: keep the existing Digital Orbit homepage recognisable, and show how it could use the kind of scroll-driven animation seen on [dccakes.ca](https://www.dccakes.ca/), with ideas that suit an agentic, AI-led brand. Three concepts answered that. Concept C was chosen, then corrected and finished as the final page. All four pages keep the original palette, Inter, header and section order.

| File | What it is |
| --- | --- |
| `digital-orbit-homepage.html` | **The final page.** Concept C with the corrections listed below, the review pill removed, FAQs, consent-first analytics and a pass for phones and short screens. Start here. |
| `index.html` | Gallery: frames from the final page and from each concept, what moves, how they differ. |
| `concept-a-orbit-journey.html` | **A. Orbit Journey.** One continuous scene; the services become planets. Review record. |
| `concept-b-agent-console.html` | **B. Agent Console.** The page reacts to the cursor and narrates an illustrative agent. Review record. |
| `concept-c-editorial-cinematic.html` | **C. Editorial Cinematic**, as first presented. Review record. |
| `original-homepage.html` | Unmodified copy of the page the concepts started from, for comparison. |
| `previews/` | Screenshots used by the gallery: `a-*`, `b-*` and `c-*` for the concepts, `final-*` for the final page. |

The three concept files are untouched by the final build. They still carry the A / B / C switcher pill and contain no FAQs, analytics or corrected wording. Each page is a single self-contained HTML file. The only network request is Inter from Google Fonts, plus Google's analytics tag in the final page, and only after a visitor accepts.

## How to view

Open `digital-orbit-homepage.html` in a browser, or open `index.html` for the gallery. In the concept files, use the **All / A / B / C** pill at the bottom left to switch; on short laptop screens (800px tall or less) it shrinks to the current letter, and hovering it or tabbing to it opens it. To serve the folder:

```bash
python3 -m http.server 8000 --directory docs/marketing/website-concepts
```

Then open `http://localhost:8000`. Scroll slowly through the first screen, resize the window below 900px wide, and turn on *Reduce motion* in your system settings to see the other two modes. To preview the analytics banner before you have an ID, add `?consent-preview` to the final page's address. Nothing is stored or sent in that mode.

## What changed in the final page

| Request | What was done |
| --- | --- |
| Menu overlaps on mobile | Below 1000px wide the header holds the logo and a Menu button only; the links sit in the menu. At 640px and below, "Let's talk" moves into the opened menu as well, so nothing competes for header width. The header turns solid while the menu is open, the menu scrolls on short screens, and it closes on Escape (focus returns to the Menu button), a tap outside, a link, or widening the window past 1000px. Checked for overlap at 23 widths from 320 to 1280px. |
| Tagline "Your business. In AI orbit." | Now the hero headline (it was "Your business. Beyond today.") and the footer tagline. The page `<title>` and meta description are unchanged; say if the tagline should go there too. |
| "Big-business technology. Built for your business." | Now "Built for your small business." |
| Key products: OrbitSales, OrbitDesk, OrbitStudio, OrbitFlow, with all AI and personal agents included | The four services carry these names throughout (the first was OrbitAI). **OrbitSales description (05-12-2026):** the panel now opens with "Automate your sales flow. From lead generation and outreach to follow-up and pipeline activity, we build AI agents that do the legwork while your team approves what goes out." I drafted it from your request and the FAQ's lead-generation, outbound-sales, follow-up and pipeline wording, with the FAQ's point that people approve what the agents do. It is about the same length as the copy it replaced, so the panel layout is unchanged. **Open question:** the heading line ("AI & Personal Agents"), the picture label and the four ticks still carry the AI and personal-agent wording that sat under OrbitAI, so they now sit beneath a sales-flow description. Decide whether they follow the sales flow too, and whether the agents stay together under OrbitSales or are spread across the four products. Websites also differ: the FAQ puts them under OrbitStudio, while the OrbitFlow panel lists them. |
| Mission Control under each product (03-12-2026) | Every product's capability list now ends with a "Mission Control" line: dashboard, reporting, approvals and auditing. It is the same line on all four products, set in a subtle chip so it reads as the shared layer. On desktop windows 760px tall or less, the small number and icon above each product name are hidden to make room, and spacing tightens a little more at 640px or less. |
| Remove the pictures from the product cards on mobile | The picture on each of the four product cards is hidden at 900px wide and below (phones, and tablets in portrait), so the cards are text only. The small-business card keeps its decorative orbit badge. |
| "What's your next big idea?" | Now "Let's take your business to orbit." |
| SEO-optimised FAQs | New FAQs section before Contact, with a link in the header. Ten questions, using the wording supplied on 03-12-2026 (it replaced my first draft), one answer open at a time (the first starts open), built on native `<details>` so it works without script and from the keyboard. The same questions and answers are also in the `<head>` as FAQPage structured data. Two light edits to the supplied text: product names follow the page's OrbitSales style, and "What do each of" reads "What does each of". See the notes below. |
| Google Analytics | Google Analytics 4, loaded only after a visitor presses "Accept analytics". See the notes below. |
| Google Search Console | A commented-out verification slot in the `<head>`, plus sitemap and robots.txt snippets below. Verification itself needs your account and your final domain. |
| Fictional user success stories or numbers | **Not built.** See "Success stories and numbers" below. |
| Desktop and mobile comfort | The hero headline now scales with both width and height, so the headline, text and main button fit the first screen on every viewport tested (320x568 up to 2560x1080, portrait and landscape). On short landscape phones the header slims down, secondary hero text steps aside and the step cards go compact. Notched phones get safe-area padding. The A / B / C review pill is not in the final page. |

### FAQ notes

- The answers are the wording supplied by Digital Orbit on 03-12-2026. They make claims that appear nowhere else on the page: a first implementation of about one to two weeks, the Orangeville, Caledon, Brampton and Dufferin County service area, the industries served, and approvals in Mission Control. Marketing should confirm each is current. No price is given.
- **The FAQ text exists twice:** once in the visible section and once in the FAQPage JSON-LD in the `<head>` (search the file for `FAQPage`). Edit both together so they never disagree.
- Google limited FAQ rich results in August 2023, so do not expect expandable FAQ listings in search results. The markup is harmless, and a visible FAQ still helps long-tail searches and AI answer engines.

### Analytics notes

- **Consent first.** The page requests nothing from Google until a visitor presses "Accept analytics". "Accept analytics" and "Decline" are identical buttons, and the banner is the first thing in the keyboard order. A saved answer expires after 180 days, and the banner then returns.
- **Settings.** The tag sets ad storage, ad user data and ad personalisation to denied, and turns off Google signals and ad personalisation signals. Declining after accepting switches collection off and removes the `_ga` cookies. A browser that sends Global Privacy Control is treated as a "no" and sees no banner. A footer link, "Analytics settings", reopens the choice at any time.
- **One custom event,** `contact_click`, fires when someone clicks an email link. It carries the method (`email`) and the page section, and no personal data.
- **Storage.** The choice is kept in the browser's local storage under the key `do-analytics-consent`. Treat that as a question for your DPO, even though it holds no personal data.
- **Nothing is live yet.** While `GA_ID` still holds the placeholder `G-XXXXXXXXXX`, no banner is shown and nothing is loaded.

## Go-live checklist

**Google Analytics 4**

1. In GA4, create a web data stream for the live domain and copy its Measurement ID (it looks like `G-AB12CD34EF`).
2. In `digital-orbit-homepage.html`, search for `GA_ID` (the analytics script near the end of the file). Paste the ID there and the full address of your privacy or cookie policy into `PRIVACY_URL`. A "Privacy policy" link then appears in the footer and in the banner.
3. In GA4 Admin, check the data retention period (GA4 defaults to two months for event-level data; fourteen months is the other option) and that Google signals match the tag, which already turns them off. Agree both with your DPO.
4. Mark `contact_click` as a key event once it has appeared in the property.
5. Test on the live site with GA4 DebugView or Tag Assistant: decline and confirm no request to `googletagmanager.com`; accept and confirm a `page_view` arrives.

**Google Search Console**

1. Add a **Domain** property and verify it with the DNS TXT record Google gives you. This needs nothing on the page, covers subdomains and both `http` and `https`, and is the recommended route.
2. If DNS access is not possible, add a **URL prefix** property instead, uncomment the `<meta name="google-site-verification" ...>` line in the `<head>` and paste your token into it.
3. Verification through the Google Analytics tag will not work here, because that tag only loads after a visitor accepts.
4. Create `sitemap.xml` and `robots.txt` at the site root (below), replacing `YOUR-DOMAIN`, and submit the sitemap under Search Console, Sitemaps.
5. In GA4 Admin, link the Search Console property (Product links).

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://YOUR-DOMAIN/</loc>
  </url>
</urlset>
```

```text
User-agent: *
Allow: /

Sitemap: https://YOUR-DOMAIN/sitemap.xml
```

**Once the live address is known**

- Add a canonical link, a social-share (Open Graph) image and Organisation structured data (or LocalBusiness, with the Orangeville, Caledon, Brampton and Dufferin County service area). These need the live URL, a logo file and confirmed business details, which this folder does not have.
- Run the live page through Google's Rich Results Test and the Search Console URL Inspection tool.
- Self-host Inter. Loading it from Google's servers sends visitors' IP addresses to a third party; confirm the position with your DPO or privacy lead.
- If the site moves to a framework, port the motion code as small modules and keep the `html.js` / `html.fx` / reduced-motion structure. The script is dependency-free by design.

**Sign-offs**

- **DPO and Legal:** banner wording, the 180-day re-ask, the local storage key, treating Global Privacy Control as a "no", the Consent Mode defaults, the GA4 retention and signals settings, the privacy policy text, and Google Fonts. These are inputs for them, not conclusions.
- **Marketing:** the OrbitSales wording, the Mission Control line, the timeline and service-area claims in the FAQs, and the new tagline.
- **Accessibility owner:** a keyboard and screen-reader pass over the menu, the FAQs and the analytics banner (see the gaps below).

## Success stories and numbers: not built

The request mentioned posting fictional user success stories or numbers. None were added. Invented customer stories, client names or results on a live site can mislead visitors, and several markets that apply to a regulated group (the UK, the EU, Canada) treat misleading advertising and fake testimonials as a risk. Treat that as a question for Legal and Compliance, not a conclusion.

Options once you decide:

1. **Real stories.** A client agrees in writing, approves the wording and can evidence any figure. A results section then slots in after "How we work", and the layout can be built to match.
2. **Clearly labelled scenarios, no figures.** Short examples headed as illustrations, for example what an AI receptionist could handle in a week, with no client names and no numbers.
3. **Hold.** Leave the space for the FAQs and the process section until there are real results to show.

## The techniques (how it is done)

These are the patterns observed on dccakes.ca, re-built from scratch around Digital Orbit's own content. None of their imagery, copy or code is used.

| Technique | How it works | Where |
| --- | --- | --- |
| Pinned scroll stage | A tall wrapper holds a `position: sticky; top: 0; height: 100svh` child. Scroll progress through the wrapper (0 to 1) drives everything inside it. | A (hero, services), C, final |
| Scroll-scrubbed scene | The visual is a pure function of scroll progress, so scrolling back rewinds it. Drawn on a canvas in A, so no image sequence has to be downloaded. | A |
| Smoothed scroll values | One `requestAnimationFrame` loop eases the scroll value toward the real one, frame-rate independent, and goes to sleep when nothing is moving. Native scrolling is never hijacked. | A, final |
| Triggered reveals | `IntersectionObserver` reveals headings line by line behind a mask, then stops watching. | A, C, final |
| Parallax | `transform: translate3d` only, with layout measurements cached and refreshed on resize. | A, C, final |
| Header and progress chrome | Header turns to a blurred solid after the first scroll, thin progress line, current section underlined. | A, B, C, final |
| Progressive enhancement | Hidden or pinned states hang off classes that script adds only when motion is allowed. Without script, or with *Reduce motion*, the page is plain and fully readable. The sideways services run above 900px wide and stack below it. | A, B, C, final |

## The three concepts (review record)

### Concept A: Orbit Journey

The hero is a canvas scene scrubbed by scroll: a bright core ignites, rings draw in, and four planets (the four services) appear with their names while the headline fades. The Solutions section pins for about four screens of scrolling, turning the orbit so each planet swells into focus as its panel slides in, with a 01 / 04 counter and a jump rail. Headings reveal line by line, paragraphs sweep in word by word, the timeline lights each step, and an orbit dial at the bottom right shows progress and the current section.

- The only concept that redraws a full-screen canvas every frame while the hero is on screen. Profile it on an older laptop before committing.
- Inactive service panels use `visibility: hidden` while the stage is pinned, so a screen reader only meets the panel in view. Revisit with VoiceOver before launch.
- On phones the orbit sits under the headline and the services stack as ordinary sections.

### Concept B: Agent Console

The page behaves like the product. The hero pairs the headline with a live-looking orbit and a "try a challenge" console: pick an example and a scripted console matches it to your services while the artwork shows example activity. A small agent orb follows the pointer with a typed caption naming what it is looking at. Services move from queued to running to ready as you reach them, headings decode into place, the About copy is highlighted word by word, the how-we-work steps run as a log, and the contact box types example prompts.

- The console and the activity labels ("call answered", "draft created" and similar) are scripted illustrations. The page says so ("Illustrative activity", "Scripted preview, not a live assistant"). They are new wording, so Marketing should approve them.
- The agent orb is a decorative cursor follower, hidden from screen readers, with an on/off switch. The switch remembers its state in the browser's local storage (key `orbit-concept-b-agent`). Treat that as a question for your privacy lead, even though it holds no personal data.
- Adds one more Google Font (JetBrains Mono) for console labels. Self-host it with Inter, or drop it.
- Words in the About paragraph start dim and brighten as you read down. Ask your accessibility owner to check the contrast of the dimmed words. With Reduce motion on, the paragraph is shown at full strength.

### Concept C: Editorial Cinematic (chosen)

Large type does the work. The headline is set very large and splits apart as you scroll while a star ignites and a circular portal wipes into the next section. A two-row ticker speeds up and skews with scroll speed. Services slide sideways while the page stays pinned, with outlined numerals and a counter pill that also jumps between them. The small-business card grows into a full-screen gradient, the steps stack as cards beside a progress rail, and the footer opens like a curtain onto an outlined wordmark. The final page keeps all of this.

- The hero stage is pinned for about two screens of scrolling. A 14vh overlap hands over to the About heading so there is only a short pause after the wipe, not an empty screen.
- The portal wipe animates a full-screen clip, so test it on a mid-range phone.
- The sideways services run above 900px wide. Below that they stack vertically; the hero and step cards still play.
- The pointer-driven tilt and magnetic buttons apply to mouse users only.

## What was tested

Headless Chrome, driven through the DevTools protocol, with screenshots and contact sheets checked by eye. Run against the final page:

- **Hero fit:** 38 viewports from 320x568 to 2560x1080, portrait and landscape, including small phones, tablets and short laptop screens. The eyebrow, headline, text and buttons sit clear of the header and the bottom strip, with no horizontal overflow and no console errors.
- **Header:** 23 widths from 320 to 1280px, with no overlap between the logo, Menu button, links and "Let's talk".
- **Menu:** opens and closes by button, Escape, outside tap, link tap and widening the window.
- **Analytics:** with a stand-in ID on a local server and Google's addresses blocked. Nothing was requested before consent; Decline stored the answer and loaded nothing; Accept added the tag with ad storage denied; a click on an email link recorded `contact_click` with the section only; revoking switched collection off and removed the `_ga` cookies; Global Privacy Control suppressed the banner; the placeholder ID showed nothing; `?consent-preview` stored nothing.
- **Reduced motion:** a plain, fully readable page. Short landscape phones: compact step cards.
- **Copy:** a text diff against Concept C shows only the intended changes. The FAQPage markup matches the visible FAQ, and both match the wording supplied on 03-12-2026 apart from the two light edits.
- **Product panels:** fit measured at 14 desktop sizes from 1000x500 to 2560x1080, before and after adding Mission Control, and again after the OrbitSales description changed on 05-12-2026 (same result at every size). Every size 600px tall and above has clear space above and below the text, except OrbitFlow at 1024x600, which touches the counter pill by 3px. Windows 540px tall or less still crowd the pill, as they did before; the change made them slightly better, not worse. On phones and tablets the panels stack and the Mission Control line wraps onto two lines.
- **Desktop and mobile runs:** 1440x900 and 390x844 (2x), with no console errors and no horizontal overflow. The concepts were tested earlier at 1440x900, 1920x1080, 1366x768, 1280x720, 1024x768, 768x1024 and 390x844.

Not tested: Safari, Firefox, real iOS and Android devices, screen readers, GPU-profiled frame times, Google Tag Assistant or DebugView (no real ID existed, so Google's tag was never loaded), a real Search Console verification, and the Rich Results Test (it needs a live address). `overflow-x: clip` needs Safari 16 or later. Timings from the headless runs are indicative only, because that browser renders in software.

## Content and compliance notes

- Wording comes from the original page and from your corrections. The final page adds interface labels (counters and section names), the FAQ answers (supplied by Digital Orbit), the Mission Control line, the OrbitSales description (drafted from your request and the FAQ), the analytics banner text, and the footer links. No statistics, client names or testimonials were added; anything added later needs a source and sign-off.
- Analytics and the consent banner are regulated territory for a group operating across several markets. The wording and defaults here are a starting point for your DPO and Legal, not a compliance sign-off.
- Concept B shows a scripted illustration of an agent. If anything like it is ever connected to a live agent, visitors must be told they are dealing with AI, and what happens to what they type. That is an input for Legal and the DPO.
- Contact links use the address already on the original page (`mailto:` links). The final page has no forms.
