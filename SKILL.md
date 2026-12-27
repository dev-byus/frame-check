---
name: frame-check
description: Use when making or fixing an animated video from code (HTML, SVG, canvas, three.js). Stills first, motion driven by time, then a script that checks every frame for things covering each other.
---

# Frame check

A way to make animated videos from code that does not look broken. It says nothing about style: colors, fonts and mood are up to the person.

## Order of work

1. **Script.** Agree on the text of the voiceover first.
2. **Stills.** Make one full-size picture for every scene. Show them and wait for a clear yes. Do not animate anything before that, because a picture is much faster to change than a video.
3. **Voice and word times.** Record or generate the voice once. Get the start time of every word (ElevenLabs Forced Alignment, Whisper with word timestamps, or a similar tool) and save it as `words.json`. Every important thing on screen starts from a word time, never from a guess.
4. **Motion.** Build it by the rules below.
5. **Check every frame** with `scripts/check_frames.py`. Fix everything it finds, then run it again.
6. **Look at the transitions yourself.** Save 4 to 6 stills around every scene change and look at them.
7. **Ask the person to watch it on a phone** before it goes out. The script cannot judge taste, and it cannot read text inside a picture.

## Rules for motion

- One function, `seek(t)`, draws the whole picture for time `t` in seconds. No CSS animations, no `setTimeout`, no `Math.random()` without a fixed seed. The same `t` must always give the same picture.
- The old thing leaves before the new thing arrives in the same place.
- Things come in from an empty side, not across text.
- Text stays sharp. Do not scale it up from a small image and do not blur it.
- One idea on screen at a time. If two things have to be read at once, split the scene.
- Hold important text for at least 1 second per 3 words (our rule of thumb).
- Nothing flashes on and off faster than 3 times per second.

## Preparing the page for the check

The page needs:

- `window.seek(t)`: draws time `t` in seconds (it may return a promise)
- `window.duration`: length in seconds
- `data-check="name"` on every element that must not be covered or cover something: titles, labels, pictures, buttons
- `data-allow="other name"` on an element that is meant to touch another one, for example a sticker on a card. Separate more names with a comma.

For canvas or 3D, also add `window.boxes()`. It returns the outline of each object on screen, in page pixels:

```js
window.boxes = () => [{ name: 'car', points: [[120, 400], [520, 400], [520, 640], [120, 640]] }]
```

Points must form a convex shape. Leave out objects that are not visible at that moment.

## Running it

```bash
pip install playwright && playwright install chromium
python scripts/check_frames.py example/demo.html --size 1080x1920 --fps 30 --save out
```

It prints every overlap with its time range and the number of frames, and saves a picture of the worst frame of each one:

```
90 frames checked, 3 things: card, tag, title
OVERLAP  1.33-1.33 s     1 frame   title x card  (worst at 1.33 s, 13064 px)
1 overlap found.
```

The demo has this mistake on purpose, so you can see what a report looks like.

Exit code 1 means it found something. `--min-area 50` sets how many square pixels count as an overlap.

## What it does not catch

- Text inside an image or a canvas texture, because to the page it is one picture.
- Bad timing, ugly colors, text that is too small, wrong facts.
- Anything that was not marked with `data-check` or listed in `boxes()`.

Never say a video is finished only because the check passed.
