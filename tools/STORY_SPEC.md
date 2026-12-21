# Story spec format (tools/story_video.py)

`python tools/story_video.py specs/<id>.json` renders `$STORY_OUT/<id>.mp4` (1280x720, about 5 min).
Add `--stills` to only write one still per scene (`<id>_sNN.png`) for a quick visual check.

```json
{"id": "story_YYYYMMDD_name", "title": "हिंदी शीर्षक", "speed": 172,
 "scenes": [ {"text": "हिंदी वाक्य...", "sky": "dawn", "els": [["sun", {"x": 640, "y": 480}], ["mount", {...}]]}, ... ]}
```

Use `specs/story_hanuman_surya.json` as the worked example (copy its mountain/forest/ground presets and element usage).

## Rules for a new story
* 30 to 36 scenes. Each scene `text` is one or two simple Hindi sentences (60 to 160 characters, Devanagari, kid-friendly).
  Total about 3000 to 3500 characters of narration gives about 5 minutes.
* Order: greeting + title card (scene 0 has a `text` overlay element with the title), story, moral, like/share/subscribe outro (last scene).
* Tell it as a traditional story, using phrases like "कथा के अनुसार". Write your own wording; never copy a published retelling.
* Respectful: gods and sages appear only as faceless silhouettes or symbols (light, lotus, rays, temple, sun, wind). No mockery, no graphic violence,
  no political or sectarian comparisons. Keep it suitable for children.
* Do not repeat a story already in `specs/` or `uploaded.json`.

## Scene fields
* `text` narration (also shown as captions). `sky`: one of dawn, sunrise, day, bright, blue, dusk, night, deep, golden, gray, storm, heaven.
* `els`: list of `[name, params]`, drawn in order (back to front): sky, sun/stars/clouds, mountains, forest/ground, buildings, characters, effects, text.
* Coordinates are pixels on a 1280x720 canvas; the ground line is y=600. `dx`/`dy` are movement in px per second during the scene.
  Scene length is about 1.2 s longer than its narration (about 6 to 13 s).

## Elements and parameters
| name | params |
|---|---|
| sun | x, y, y1 (end y, rises or sets), r, color [r,g,b], glow |
| stars | n, maxy |
| clouds | n, y0, y1 (y range), speed, fall (px/s downward), color, alpha, seed |
| mount | layers: list of [color, base_y, amplitude, wavelength, phase]; copy MT_* presets from the Hanuman spec |
| forest | y, n, h, color, sway (0 = still), seed |
| ground | y (use 600), color |
| hut | x, y, s |
| temple | x, y, s, color |
| cave | x, y, s |
| heaven | (none) cloud floor with golden pillars |
| person | x, y, s, kind (man, woman, indra), pose (stand, pray), color, dx, flip, still |
| monkey | x, y, s, pose (sit, stand, leap, fall, lie), pose2 + switch (0 to 1, change pose part-way), angle, dangle, dx, dy, flip, bob, color |
| elephant | x, y, s, dx, flip, color (carries a crowned silhouette) |
| rahu | x, y, r, dx (dark swirl with glowing eyes; use for any dark spirit or villain, symbolic only) |
| eclipse | x, y, r, c0, c1 (cover amount over the scene) |
| lotus | x, y, s (glowing lotus) |
| rays | x, y, n, color, alpha, len, speed (light beams from a point) |
| wind | n, color, alpha, speed, y0, y1 |
| birds | n, y, speed, color |
| petals | n, colors |
| diya | x, y (oil lamp) |
| vajra | x1, y1, x2, y2 (lightning bolt) |
| flash | dur (white flash at scene start) |
| text | text, y, size, fill [r,g,b], sw, t0, t1 (seconds within the scene) |

A person or animal can be drawn from the `monkey` and `person` sprites only. For other characters (a boy, a king, a deer, a cow)
use `person` (kind man or woman, any color, different scale `s`) or tell the story with symbols and scenery
(sun, rays, lotus, temple, river of wind lines, clouds, a hut, a cave). Do not invent new element names.

## Narration speed
Use `"speed": 172` in every story spec (a brisk, clear pace; about 5 min for 3000 to 3500 characters).

## Thumbnail (required)
Add a `"thumb"` object to the spec and render it with `STORY_OUT=/home/claude/out python3 tools/make_thumbnail.py specs/<id>.json`
(writes `<id>_thumb.jpg`, 1280x720). Copy it to `thumbs/<id>.jpg` in the repo; YouTube fetches it from the raw GitHub link.
Design for children AND parents: one huge bright scene with the story's most surprising moment, a short curious Hindi hook in
two lines (max about 14 characters per line, e.g. "सूरज को फल\nसमझ लिया?!"), a red ribbon with the story name, and a yellow "नई कथा" badge.
```json
"thumb": {"sky": "sunrise", "t": 3.0,
  "els": [["sun", {"x": 880, "y": 380, "r": 175, "color": [255, 70, 40], "glow": 1.4}],
          ["rays", {"x": 880, "y": 380, "alpha": 55, "len": 1400, "n": 16}],
          ["mount", {"layers": [[[130, 70, 120], 640, 150, 170, 0.3], [[80, 45, 95], 690, 110, 120, 2.0]]}],
          ["monkey", {"pose": "leap", "x": 400, "y": 735, "s": 2.1, "angle": 22, "bob": false}]],
  "hook": "सूरज को फल\nसमझ लिया?!", "sub": "बाल हनुमान की कथा", "badge": "नई कथा"}
```
Keep the top 300 px free of characters (the hook sits there). Look at the finished jpg with Read; fix overlaps before using it.
