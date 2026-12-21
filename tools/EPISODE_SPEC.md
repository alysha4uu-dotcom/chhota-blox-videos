# Series episode spec (tools/build_episode.py, explainer-video engine, paper-cut storybook look)

`python3 tools/build_episode.py series/<series>/epNN.json` renders `$STORY_OUT/<id>.mp4` (1920x1080, 24 fps, about 5 min, under 70 MB)
and `$STORY_OUT/<id>_thumb.jpg` (1280x720). Add `--stills` to only write one still per scene (`<id>_still_<seconds>.jpg`) for a fast visual
check (it also makes the voice, which takes about 4 minutes the first time; voice files are cached in /tmp/ep_work while the text is unchanged).

Worked example: `series/ramayan/ep01.json` (copy its helper presets: mountains per sky, palace, persons, petals, lamps).
Story plan for the whole series: `series/<series>/bible.json` (one entry per episode: hook, summary, cliffhanger, thumbnail hook).

```json
{"id": "ramayan_epNN", "title": "रामायण भाग N: ...", "speed": 160,
 "scenes": [ {"text": "हिंदी वाक्य...", "sky": "dawn", "els": [["sun", {...}], ["palace", {...}], ["person", {...}]], "cam": {"z0": 1.0, "z1": 1.12}} ],
 "thumb": {"sky": "golden", "t": 3.0, "els": [...], "hook": "दो लाइन\nहुक", "sub": "रामायण · भाग N", "badge": "नई कथा"}}
```

## Rules for an episode (also see series/<series>/bible.json "rules")
* 30 to 36 scenes, 3300 to 3600 Devanagari characters of narration in total with `"speed": 160` (about 5 minutes; episode 1 had 3000 characters at speed 172 and ran 4:35, so write a little more). Each scene `text` is 1 or 2 simple Hindi sentences (60 to 150 chars).
* Scene 0: the episode's `hook_hi` first (a question or surprise, never "नमस्कार" first), then a title text overlay `रामायण · भाग N` + the episode title.
* Episodes 2 to 30: scene 1 is a 10 to 15 second "पिछली बार..." recap of the previous cliffhanger. Last story scene = the `cliffhanger_hi`, then an "अगली कड़ी में..." text overlay, then a final like/subscribe/bell scene.
* Tell it in your own simple Hindi wording, as a traditional story ("कथा के अनुसार"). Never copy a published retelling.
* Respectful and child-safe. Every person is a faceless paper cut-out. No graphic violence (use light arrows, flashes, shadows, wind, fallen banners). Villains are dark silhouettes (`ravan`, `shadow`, person kind `demon`).
* Do not use element names that are not in the table below.

## Canvas
1280x720 logical pixels (scaled to 1080p). The ground line is y=600. Elements are drawn in list order, back to front:
sky (from `sky`), sun/moon/stars/clouds, mountains, forest/ground/river/sea, buildings, characters, effects, text.
`sky`: dawn, sunrise, day, bright, blue, dusk, night, deep, golden, gray, storm, heaven.
`cam`: optional `{z0, z1, x0, x1, y}` slow zoom and pan (zoom 1.0 to 1.15 is gentle); the default alternates push-in and pull-out.
A scene lasts about 1.1 s longer than its narration. Scenes dissolve into each other.

## Elements (name: params)
| name | params |
|---|---|
| sun | x, y, y1 (end y), r, color [r,g,b], glow |
| moon | x, y, r |
| stars | n, maxy |
| clouds | n, y0, y1, speed, fall, alpha, color |
| mount | layers: list of [color, base_y, amplitude, wavelength, phase] (copy the MT presets in ep01 generator: dawn, day, dusk, night) |
| mountain | x, y, s, color, herb (true = glowing Sanjeevani herb) |
| forest | y (use 612), n, h, color, sway |
| tree | x, y, s, color, fruit [r,g,b] |
| ground | y (use 600), color |
| river / sea | y, color (animated waves) |
| hut | x, y, s, flip |
| palace | x, y, s, color, dome, lit |
| temple | x, y, s, color |
| cave | x, y, s |
| boat | x, y, s, dx, flip |
| bridge | x0, x1, y, n, build (seconds to appear from left to right): floating stones with "राम" |
| person | x, y (feet), s (1.2 to 2.2), kind, pose, hold, dx, dy, flip, still, halo, small, color, skin, crown |
| ravan | x, y, s, dx, flip (ten-headed dark silhouette, villain) |
| monkey | x, y, s, pose (stand, sit, leap, fly), hold (mace), color, glow, crown, dx, dy, angle, flip |
| bird | x, y, s, pose (fly, rest), color, dx, dy, angle, flip (Jatayu: big, color [135,90,60]) |
| deer | x, y, s, golden (default true), dx, flip |
| squirrel | x, y, s, dx, flip |
| elephant | x, y, s, color, dx, flip |
| chariot | x, y, s, dx, flip (flying Pushpak) |
| shadow | x, y, s, dx (dark spirit with red eyes) |
| rays | x, y, n, color, alpha (about 40 to 70), len, speed |
| lotus | x, y, s |
| diya | x, y, s |
| lamps | n, y, rate, s (a row of diyas lighting one by one) |
| petals | n, colors |
| birds | n, y, speed, color |
| wind | n, color, alpha, speed, y0, y1 |
| flash | dur |
| darken | a (0 to 1) |
| line | Lakshman Rekha: `{x, y, rx, ry, t0}` glowing ring, or `{x1,y1,x2,y2,t0}` line |
| arrow | x1, y1, x2, y2, t0, dur (flying arrow of light) |
| heaven | (none) cloud floor with golden pillars |
| text | text, x, y, size, fill [r,g,b], t0, t1 (seconds inside the scene) |

`person.kind` presets: ram (blue, crown, halo, bow), lakshman (crown, bow), sita (halo, braid), king (white beard, crown), queen, sage (white beard, staff),
old (bent old woman with staff, for Manthara), villager, woman, boy, boatman, demon (horns, red eyes), monk (disguise).
`person.pose`: stand, pray, point, up. `person.hold`: none, bow, staff, mace. Set `color` (clothes) and `skin` to tell similar characters apart.
Use `monkey` with `color` [230,140,50] + `hold: "mace"` + `glow: true` for Hanuman; other vanars use browns. Make the character big (`s` 1.5 to 2.4) in close shots.

## Thumbnail (required)
Bright, one surprising moment, huge two-line hook (max about 14 characters per line, from the bible `thumb_hook_hi`), a red ribbon `sub`, a yellow `badge`.
Keep the top 300 px free (the hook sits there; leave space on the left half). Check `<id>_thumb.jpg` with Read; fix `thumb` and redo (max 3 tries).
