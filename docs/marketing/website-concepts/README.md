# Digital Orbit homepage: scroll-motion concepts

Prepared 02-12-2026. Design prototypes for review, not production code. Nothing here has been committed to the repository or put on the live site.

## What this is

The brief: keep the existing Digital Orbit homepage recognisable, and show how it could use the kind of scroll-driven animation seen on [dccakes.ca](https://www.dccakes.ca/), with ideas that suit an agentic, AI-led brand. Three concepts answer that in different ways. All three keep the original palette, Inter, header, section order and wording.

| File | What it is |
| --- | --- |
| `index.html` | Gallery: frames from each concept, what moves, how they differ. Start here. |
| `concept-a-orbit-journey.html` | **A. Orbit Journey.** One continuous scene; the services become planets. |
| `concept-b-agent-console.html` | **B. Agent Console.** The page reacts to the cursor and narrates an illustrative agent. |
| `concept-c-editorial-cinematic.html` | **C. Editorial Cinematic.** Large type, masked reveals and a pinned horizontal story. |
| `original-homepage.html` | Unmodified copy of the page the concepts start from, for comparison. |
| `previews/` | Screenshots used by the gallery. |

Each concept is a single self-contained HTML file. The only network request is Inter from Google Fonts.

## How to view

Open `index.html` in a browser, then use the **All / A / B / C** pill at the bottom left of any concept to switch. Or serve the folder:

```bash
python3 -m http.server 8000 --directory docs/marketing/website-concepts
```

Then open `http://localhost:8000`. Scroll slowly through the first screen, resize the window below 900px wide, and turn on *Reduce motion* in your system settings to see the other two modes.

## The techniques (how it is done)

These are the patterns observed on dccakes.ca, re-built from scratch around Digital Orbit's own content. None of their imagery, copy or code is used.

| Technique | How it works | Where |
| --- | --- | --- |
| Pinned scroll stage | A tall wrapper holds a `position: sticky; top: 0; height: 100svh` child. Scroll progress through the wrapper (0 to 1) drives everything inside it. | A (hero, services), C |
| Scroll-scrubbed scene | The visual is a pure function of scroll progress, so scrolling back rewinds it. Drawn on a canvas in A, so no image sequence has to be downloaded. | A |
| Smoothed scroll values | One `requestAnimationFrame` loop eases the scroll value toward the real one, frame-rate independent, and goes to sleep when nothing is moving. Native scrolling is never hijacked. | A |
| Triggered reveals | `IntersectionObserver` reveals headings line by line behind a mask, then stops watching. | A, C |
| Parallax | `transform: translate3d` only, with layout measurements cached and refreshed on resize. | A, C |
| Header and progress chrome | Header turns to a blurred solid after the first scroll, thin progress line, current section underlined. | A, B, C |
| Progressive enhancement | Hidden or pinned states hang off classes that script adds only when motion is allowed. Without script, or with *Reduce motion*, the page is plain and fully readable. Below 900px wide nothing pins. | A, B, C |

## Concept A: Orbit Journey

The hero is a canvas scene scrubbed by scroll: a bright core ignites, rings draw in, and four planets (the four services) appear with their names while the headline fades. The Solutions section pins for about four screens of scrolling, turning the orbit so each planet swells into focus as its panel slides in, with a 01 / 04 counter and a jump rail. Headings reveal line by line, paragraphs sweep in word by word, the timeline lights each step, and an orbit dial at the bottom right shows progress and the current section.

Points to know:

- The only concept that redraws a full-screen canvas every frame while the hero is on screen. Profile it on an older laptop before committing.
- Inactive service panels use `visibility: hidden` while the stage is pinned, so a screen reader only meets the panel in view. Revisit with VoiceOver before launch.
- On phones the orbit sits under the headline and the services stack as ordinary sections.

## Concept B: Agent Console

The page behaves like the product. The hero pairs the headline with a live-looking orbit and a "try a challenge" console: pick an example and a scripted console matches it to your services while the artwork shows example activity. A small agent orb follows the pointer with a typed caption naming what it is looking at. Services move from queued to running to ready as you reach them, headings decode into place, the About copy is highlighted word by word, the how-we-work steps run as a log, and the contact box types example prompts.

Points to know:

- The console and the activity labels ("call answered", "draft created" and similar) are scripted illustrations. The page says so ("Illustrative activity", "Scripted preview, not a live assistant"). They are new wording, so Marketing should approve them.
- The agent orb is a decorative cursor follower, hidden from screen readers, with an on/off switch. The switch remembers its state in the browser's local storage (key `orbit-concept-b-agent`). Treat that as a question for your privacy lead, even though it holds no personal data.
- Adds one more Google Font (JetBrains Mono) for console labels. Self-host it with Inter, or drop it.
- Nothing pins for long, so scrolling itself stays ordinary. The work is in many small pointer and state effects, which is also where most of its script lives.

## Concept C: Editorial Cinematic

Large type does the work. The headline is set very large and splits apart as you scroll while a star ignites and a circular portal wipes into the next section. A two-row ticker speeds up and skews with scroll speed. Services slide sideways while the page stays pinned, with outlined numerals and a counter pill that also jumps between them. The small-business card grows into a full-screen gradient, the steps stack as cards beside a progress rail, and the footer opens like a curtain onto an outlined wordmark.

Points to know:

- The hero stage is pinned for about two screens of scrolling. A 14vh overlap hands over to the About heading so there is only a short pause after the wipe, not an empty screen.
- The portal wipe animates a full-screen clip, so test it on a mid-range phone.
- The sideways services run above 900px wide. Below that they stack vertically; the hero and step cards still play.
- The pointer-driven tilt and magnetic buttons apply to mouse users only.

## Taking one forward

1. **Pick a direction, or a hybrid.** The concepts are independent, but they combine well, for example A's hero with C's typography.
2. **Remove the review scaffolding.** Delete the `<nav class="concept-switcher">` element and its `.concept-switcher` CSS from the chosen file.
3. **Self-host Inter.** Loading it from Google's servers sends visitors' IP addresses to a third party. Confirm the position with your DPO or privacy lead.
4. **Port the motion code.** The scripts are dependency-free by design. If the site moves to a framework, keep the scroll maths in small modules and keep the `html.js` / `html.pin` / reduced-motion structure.
5. **Test on real devices.** See the gaps below.

## What was tested

Headless Chrome, driven through the DevTools protocol: scroll sweeps with screenshots at 1440x900, 1920x1080, 1366x768, 1280x720, 1024x768, 768x1024 and 390x844 (2x), plus *Reduce motion*. Checked: console errors, horizontal overflow, overlap by eye on contact sheets, and a text diff against the original page.

Not tested: Safari, Firefox, real iOS and Android devices, screen readers, GPU-profiled frame times. `overflow-x: clip` needs Safari 16 or later. Browser-side timings from the headless runs are indicative only, because that browser renders in software.

## Content and compliance notes

- All wording comes from the original page. Concepts add only interface labels (counters, section names, a skip link). No statistics, client names or testimonials were added; anything added later needs a source and sign-off.
- Concept B shows a scripted illustration of an agent. If it is ever connected to a live agent, visitors must be told they are dealing with AI, and what happens to what they type. That is an input for Legal and the DPO, not a conclusion.
- Contact links use the address already on the original page (`mailto:` links). No forms, cookies or analytics are included, so a consent banner is a separate piece of work.
