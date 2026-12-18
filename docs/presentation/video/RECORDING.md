# Recording the phone call for the film

The film is 2:30. Seconds 0:06 to 1:00 are a slot for one real phone call. Everything else is built.
The hackathon asks for a live call in the first 10 to 15 seconds, on a phone
(`docs/HACKATHON_GUIDE.md` sections 7 and 8). The film cuts to the call at 0:06.

## What to record (54 seconds, one take)
Phone flat on a desk, on speaker, camera above it, landscape, 1080p or better. Quiet room.
Do not show the Twilio Console, keys, or any number other than the training line.

| Film time | In the footage | What must be heard or seen |
|---|---|---|
| 0:06 | 0:00 | The call is already connected. Start the clip after the disclaimer ends. |
| 0:07 to 0:16 | 0:01 to 0:10 | You speak first: "911, what is the address of the emergency?" She answers. |
| 0:17 to 0:32 | 0:11 to 0:26 | Ask if he is awake, then how he is breathing. She says he is gasping. |
| 0:33 to 0:42 | 0:27 to 0:36 | You call the arrest and tell her to get him flat on the floor. |
| 0:43 to 0:52 | 0:37 to 0:46 | You give compressions. She counts out loud. Talk over her once so she stops. |
| 0:53 to 0:59 | 0:47 to 0:53 | Press star. The line starts the debrief. |

If the take runs long, trim it to 54 s with any editor. Keep the first 10 s untouched.

## Drop it in
1. Save the clip as `assets/call.mp4`.
2. In `compositions/call.html`, add `data-hidden` to the `#call-ph` div. That hides the placeholder card.
3. In `index.html`, in `data-composition-variables`, set the defaults:
   - `callVideo` to `assets/call.mp4`
   - `recStamp` and `compStamp` to the two times on that call's report page. If the report has none,
     delete the two stamp plates (`call-c4`, `call-c5`); never type a time the report does not show.
   - `tryAt` to the public site address and the training number.
4. If the caption plates land on the wrong moment, change their `data-start` in
   `compositions/call.html` (ids `call-c1` to `call-c7`).
5. `npx hyperframes check`, then `npx hyperframes render --output renders/under150.mp4`.

## If the render stops with an ffmpeg error
On this Mac, Homebrew's ffmpeg cannot find `libdav1d` (the library is installed but not linked).
Run `brew link dav1d` once, or `brew reinstall ffmpeg`. `npx hyperframes doctor` shows FFmpeg as ok after that.

## Sound
The call carries its own sound. The rest is narrated by the Mac's built-in voice (Samantha): the lines are in
`assets/vo/script.json`, one audio file each in `assets/vo/`. To use your own voice, record each line and
replace the file of the same name; keep each one no longer than the file it replaces. There is no music.
To add a track, put the file in `assets/` and add
`<audio id="music" class="clip" data-start="0" data-duration="150" data-track-index="4" data-volume="0.14" src="assets/music.m4a">`
to `index.html`. Use only music you have the right to publish.

## Upload (yours to do)
Public or unlisted-public on YouTube, under 3:00. Put the content note, the site link, the training
number and the list of tools used in the description.

## Where each number comes from
See the bottom of `SPEC.md`.
