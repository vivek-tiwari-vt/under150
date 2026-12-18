# Design direction: the instrument

Under150 is used by 911 trainees in the middle of a stressful practice call, and by trainers reading the debrief afterwards. The screen should be the calmest thing in the room. One thing on it moves on its own: the clock.

## Where the direction comes from

- **Dark cockpit (aviation).** Indicators stay dark while everything is normal and light up only when something needs the crew, so whatever is lit is worth looking at. Sources: NASA NTRS, *Douglas flight deck design philosophy* (1990); the Airbus "lights out" annunciation philosophy.
- **High-performance HMI (ISA-101, process control).** Screens are grey in the normal state and use colour only for abnormal states. A value is shown against its normal range, not as a bare number. A state is never carried by colour alone, so every state also gets a word or a glyph. In short: "When everything is coloured, nothing stands out." Sources: lighthouse-ops.com.au, *ISA-101: HMI screens operators can read at 3am*; aevus.io, *ISA-101 HMI design philosophy*.
- **9-1-1 call-taking research.** Call-takers already work across three to five monitors (CAD, radio, maps, email), and the field worries about information overload. A practice tool should add one calm surface, not another busy one. Source: Dash, Neustaedter et al., *The Design and Evaluation of Emergency Call Taking User Interfaces for NG 9-1-1*, Frontiers in Human Dynamics, 2022.
- **Motion timing.** Interface motion should run 100 to 500 ms, about 150 ms for small feedback and 250 ms for larger changes. Frequently repeated interactions get no animation. `prefers-reduced-motion` means less motion, not none of the information. Sources: Nielsen Norman Group, *Executing UX animations: duration*; web.dev, *prefers-reduced-motion*.

## Principles

1. **Signal colours mean a line.** Amber, red and green are only ever the 1:30 line, the 2:30 line, and "done before its line". The one other colour is the blue accent, used for the thing to press and for keyboard focus. It sits far from all three signals.
2. **The clock is the instrument.** Every time on the site appears against the same range: 0:00 to 3:00, with a mark at 1:30 and a mark at 2:30. This holds for the landing hero, the console track, the report times and the replay bar. The hero clock is the one loud element on the site; everything around it stays quiet.
3. **Colour plus a word or glyph.** A green chip carries a ✓ and an amber one carries !. A missed line says "Not heard", not just red.
4. **One surface, left-aligned, read top to bottom.** Few words. A section that repeats another is cut (D42 removed "How a call goes" and the who-decides list).
5. **Say what happened, from the trainee's side.** Report copy reads like a trainer after a shift, for example "Recognition at 1:12. 18 seconds to spare."

## Colour

Light and dark, one token list. Each token in `web/styles.css` is a `light-dark()` pair in OKLCH; `web/fx.js` pins a theme with `data-theme` and otherwise the system setting decides. Contrast below is against `--bg` / `--surface`, measured in the browser from the computed colours on Dec 18, 2026 (canvas readback of each token, WCAG ratio).

| Token | Use | Light | Dark |
|---|---|---|---|
| `--text` | body and headings | 16.4 / 17.3 | 16.2 / 15.0 |
| `--muted` | secondary text | 7.0 / 7.4 | 8.7 / 8.1 |
| `--amber` | the 1:30 recognition line, and anything that crossed it | 5.4 / 5.7 | 10.1 / 9.4 |
| `--red` | the 2:30 instructions line, and anything that crossed it | 5.8 / 6.1 | 6.6 / 6.2 |
| `--green` | done before its line | 5.3 / 5.6 | 9.6 / 8.9 |
| `--accent` | primary button, selected call, focus ring | 6.0 / 6.3 | 9.0 / 8.4 |

Borders are alpha (`--line`, `--field`), so they blend into whatever is behind them. Dark mode gets depth from lighter surfaces; shadows (`--shade`) exist only in light mode, where they can be seen. Call types have no colours of their own.

## Type

- **Display: DIN**, from fonts already on the device (`Bahnschrift` on Windows, `DIN Alternate` on Apple, then condensed fallbacks). DIN is the face of gauges and road signs, which is what the clock is. Used for headings and every clock readout. No font download.
- **Body:** the system UI stack at 400 and 600.
- **Clock digits** are an odometer (`FX.odo`): each digit is a column that rolls to its value, and the column is as wide as its widest digit, so nothing jitters. Monospace is kept for card line ids (`L7`) and CSV only.
- **Headings** are 700 with line-height 1.05. Body text has line-height 1.55 and a measure of at most 68ch.
- **Sentence case** throughout. No all-caps labels and no eyebrow text above headings.

## Spacing and shape

- A 4 px base. Tokens: 4, 8, 12, 16, 24, 32, 48, 64. Sections are 64 px apart on desktop and 48 px on phones.
- Panels have a 20 px radius. Anything that sits in a panel's corner takes outer radius minus padding (`.panel { --pad }`), so nested corners stay concentric. Loose controls are 10 px.
- Touch targets are at least 44 × 44 px. The main action on each screen is the biggest thing to hit: 56 px on the hero, 60 px for Answer.
- `.stage` uses `dvh`, so mobile Safari's bars don't cut the screen off.
- Layout runs from 375 px to 1440 px. The content column is at most 1120 px wide. The practice console is three columns on wide screens and stacks to one column below 820 px, transcript first.

## Motion

Motion answers an action or shows what changed. The live console stays near-still: the trainee is on a timed call, and the per-second call clock does not animate.

| What | How | Why |
|---|---|---|
| Landing clock sweep | 6 s, once, digits roll, the fill takes the line's colour as it crosses | The single orchestrated moment: it shows what the product measures |
| Headline | Clock digits resolve into the words, 0.9 s, once | The page opens on the instrument |
| Theme toggle | The new theme spreads from the button as a circle (View Transitions); icons trade places through a blur | Shows where the change came from |
| Report times | Digits roll from 0:00 to the time | The number arrives; it is not swapped in |
| Screens of a practice call | 420 ms wipe from the top | An entrance with weight |
| Landing headings | Wipe tied to scroll position (`animation-timeline: view()`) | Moves exactly as far as you scroll |
| Status turns ok | Circle closes, tick draws, line pulses once | "Saved" is felt, not just read |
| Pins, ✓ marks, transcript lines | 220 to 320 ms spring | Shows what just changed |
| Buttons | Squash to 96% on press, spring back | Feedback |
| Disagree form, "How this is counted" | The same element grows open | The eye never loses it |
| Ringing | Pulse and handset shake; the header and footer dim | A real state: someone is waiting, and the call is the only thing lit |
| Library and picker rows | Pointing at one dims the rest | Stages the focus |

Bar fills and dots move with `transform` or `clip-path`, never `width` or `left`. Under `prefers-reduced-motion: reduce` the clock is drawn at 2:30, the headline is plain text, the theme flips at once, and every transition is instant.

Figures on the Why page draw when they scroll into view (dots wipe in, bars grow, numbers roll), once.

## Charts

One number, one mark: a 100-dot grid for "6 to 10 in 100", a single split bar for a share, and the call clock (0:00 to 4:00 there) for a time against the benchmarks. Values and labels are in text colours; the mark is the accent, the remainder is neutral. Amber and red keep their meaning: they mark the 1:30 and 2:30 benchmarks and the stretch past 2:30. Every figure sits next to its source link (D43).

Considered and left out, because no screen has the scene for them: drag-and-lift, swipe actions, delete-collapse, avatar fan-out, a toast stack, a depth carousel, rubber-band scrolling, multiply blending.

## Voice

- Write as a trainer talking to a trainee: plain dispatch-floor words, short sentences, the trainee as "you".
- Name times exactly ("Recognition at 1:12. 18 seconds to spare."). Say what the simulation measures and what it doesn't. It does not measure physical compressions.
- Never use certified, approved, endorsed, guarantee or lifesaving (`tests/test_banned_words.py`). The fixed safety copy (`DISCLAIMER`, `NOT_A_PROTOCOL`, the training banner, the badge "Simulator, not a phone call") is never reworded.
