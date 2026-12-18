# Review notes: Under150 submission film (draft)

## What it is
A 2:30 film, 1920 x 1080, 30 fps. The strip at the bottom counts the film's own time on the site's
0:00 to 3:00 scale, so the film ends on the 2:30 mark it is about. Eight scenes: open, call, report,
analysis, library, why, how, end. Seconds 0:06 to 1:00 are a slot for a real phone call that is not recorded yet.

## Calls made
- The film is as long as the benchmark. Considered and not built: a narrated walkthrough (no voice
  source on this machine), and a screen capture of the site (the rules want a phone, not a browser).
- The report scene shows the site's saved sample report (0:13, 0:21, card line L1) and says "sample".
  The call's own times appear only as stamps over the footage, labelled "Call clock".
- Second cut (Dec 18): dark look, a three-beat opening, a colour wipe on each scene change, a Caramel-2 narrator
  and a synthesized music bed. Both were made on this machine; no account or key was used. The narration
  was checked by transcribing it (whisper small.en); three garbled takes were redone. The opening line runs
  0.8 s past the first cut.

## Measured
- `npx hyperframes check`: passes. Two warnings kept on purpose: `audio_clip_silent` (the placeholder
  clip is silent) and `timeline_track_too_dense` (the call scene holds seven caption plates).
- Footage hand-off: tested with a colour-bar clip. It showed full frame, in sync, with the plates over it.
  `recStamp` and `tryAt` reached their scenes when set in `index.html`.
- Every number on screen is listed with its source at the bottom of `SPEC.md`.

## Not checked
- The narration was measured, not heard: the render has an audio stream at a mean of -18.9 dB and a peak of -1.6 dB.
  Whether each line lands on its picture was checked only by its length against its scene's slot.
- No frame was checked at phone width.
- The caption plates are timed to the script in `RECORDING.md`, not to a real take. Expect to move them.
- The Twilio feature list is true of the code (`adapters/twilio/twiml.py`, `web/report.js`). The README
  still lists the live phone path as not yet tried on a real call.

## Weakest shot
The call slot. Until real footage is in, 54 of 150 seconds are a placeholder card.
After that, the music: it was generated from a prompt and nobody has listened to it.
