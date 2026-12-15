# Design direction: the quiet console

Under150 is used by 911 trainees in the middle of a stressful practice call, and by trainers reading the debrief afterwards. The screen should be the calmest thing in the room. One thing on it moves on its own: the clock.

## Where the direction comes from

- **Dark cockpit (aviation).** Indicators stay dark while everything is normal and light up only when something needs the crew, so whatever is lit is worth looking at. Sources: NASA NTRS, *Douglas flight deck design philosophy* (1990); the Airbus "lights out" annunciation philosophy.
- **High-performance HMI (ISA-101, process control).** Screens are grey in the normal state and use colour only for abnormal states. A value is shown against its normal range, not as a bare number. A state is never carried by colour alone, so every state also gets a word or a glyph. In short: "When everything is coloured, nothing stands out." Sources: lighthouse-ops.com.au, *ISA-101: HMI screens operators can read at 3am*; aevus.io, *ISA-101 HMI design philosophy*.
- **9-1-1 call-taking research.** Call-takers already work across three to five monitors (CAD, radio, maps, email), and the field worries about information overload. A practice tool should add one calm surface, not another busy one. Source: Dash, Neustaedter et al., *The Design and Evaluation of Emergency Call Taking User Interfaces for NG 9-1-1*, Frontiers in Human Dynamics, 2022.
- **Motion timing.** Interface motion should run 100 to 500 ms, about 150 ms for small feedback and 250 ms for larger changes. Frequently repeated interactions get no animation. `prefers-reduced-motion` means less motion, not none of the information. Sources: Nielsen Norman Group, *Executing UX animations: duration*; web.dev, *prefers-reduced-motion*.

## Principles

1. **Grey means normal.** Surfaces, borders, buttons and text are neutral. A coloured pixel is always one of the three signal states.
2. **The clock is the instrument.** Every time on the site appears against the same range: 0:00 to 3:00, with a mark at 1:30 and a mark at 2:30. You read where you are against the line, not a bare number. This holds for the landing hero, the console track, the report times and the replay bar.
3. **Colour plus a word or glyph.** A green chip carries a ✓ and an amber one carries !. A missed line says "Not heard", not just red.
4. **One surface, left-aligned, read top to bottom.** No decorative cards, gradients or shadows. Separation comes from 1 px lines and a single step of surface lightness.
5. **Say what happened, from the trainee's side.** Report copy reads like a trainer after a shift, for example "Recognition at 1:12. 18 seconds to spare."

## Colour

| Token | Hex | Use | Contrast on `--bg` |
|---|---|---|---|
| `--bg` | `#0F1114` | page | |
| `--surface` | `#16191D` | panels, inputs | |
| `--raised` | `#1D2126` | hover, selected rows | |
| `--line` | `#2B3038` | 1 px borders, track | |
| `--text` | `#E6E8EB` | body and headings | 15.4:1 |
| `--muted` | `#A0A7B1` | secondary text | 7.8:1 |
| `--amber` | `#E8A33C` | the 1:30 recognition line, and anything that crossed it | 8.8:1 |
| `--red` | `#F0635B` | the 2:30 instructions line, and anything that crossed it | 6.0:1 |
| `--green` | `#46C688` | done before its line | 8.7:1 |
| `--focus` | `#8AB4F8` | keyboard focus ring only | 9.0:1 |

The primary button is light grey on dark, not amber, because amber belongs to the 1:30 line. Call types have no colours of their own; the library groups them under headings instead.

## Type

- **One family.** The system UI stack (`system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`) at weights 400 and 600. It is already installed, readable at small sizes, and needs no font download.
- **Every time uses `font-variant-numeric: tabular-nums`**, so digits don't jitter as the clock runs. Monospace is kept for card line ids (`L7`) and CSV only.
- **Scale ratio 1.25 on a 16 px base:** 13, 14, 16, 20, 25, 31, 39. The clock readout is 56 to 96 px, fluid with `clamp()`.
- **Headings** are 600 weight with line-height 1.15 and slightly tightened tracking. Body text has line-height 1.55 and a measure of at most 68ch.
- **Sentence case** throughout. No all-caps labels and no eyebrow text above headings.

## Spacing and shape

- A 4 px base. Tokens: 4, 8, 12, 16, 24, 32, 48, 64.
- Sections are 64 px apart on desktop and 48 px on phones.
- Radius is 8 px on surfaces and 6 px on controls. No shadows.
- Touch targets are at least 44 × 44 px.
- The 0:00 to 3:00 bar is the one time instrument: landing hero, report times, the drill clock (with the first try as a neutral mark) and a 72 px mini bar beside each time in the trainer view. Below 560 px the 3:00 label is dropped so it never crowds 2:30.
- Layout runs from 375 px to 1440 px. The content column is at most 1120 px wide. The practice console is three columns on wide screens and stacks to one column below 820 px, transcript first.

## Motion

| What | Duration | Why |
|---|---|---|
| Landing clock sweep | 6 s, once, then holds at 2:30 | The single orchestrated moment: it shows what the product measures |
| Ringing pulse | 2.4 s loop, only while the line rings | A real state: someone is waiting |
| Event chip and transcript line appear | 150 ms fade | Shows what just changed |
| Button press and hover | 120 ms | Feedback |
| Replay ticks | 150 ms each, staggered | Shows the call in order |

Bar fills and dots move with `transform` (a 0 to 1 value, `--k`), never `width` or `left`, so the sweep never re-lays out the page. There are no scroll-in reveals, looping decoration or parallax. Under `prefers-reduced-motion: reduce` the clock is drawn already at 2:30, the ring is a static outline, and every transition is instant.

## Voice

- Write as a trainer talking to a trainee: plain dispatch-floor words, short sentences, the trainee as "you".
- Name times exactly ("Recognition at 1:12. 18 seconds to spare."). Say what the simulation measures and what it doesn't. It does not measure physical compressions.
- Never use certified, approved, endorsed, guarantee or lifesaving (`tests/test_banned_words.py`). The fixed safety copy (`DISCLAIMER`, `NOT_A_PROTOCOL`, the training banner, the badge "Simulator, not a phone call") is never reworded.
