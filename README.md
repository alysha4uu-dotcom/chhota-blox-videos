# Untold Saga

Hindi mythology storytelling videos (16:9, ~12-15 min), made automatically: AI-illustrated
scenes with Ken Burns pan/zoom, native Hindi narration, burned-in captions, uploaded daily to
YouTube.

## Current pipeline (image + Ken Burns)
- `series/<series>/<ep>.shots` — episode script: one `[shot]` block per scene, each with an
  `image:` prompt (English, used for AI art generation), a `pan:` style (`in`/`out`/`left`/`right`/`static`),
  and one or more Hindi narration lines (each line = one voice clip + one caption).
- `tools/shots_dsl.py` parses `.shots` files.
- `tools/image_pollinations.py` generates one illustrated image per shot via Pollinations
  (`gen.pollinations.ai`, Flux model). `STYLE_SUFFIX` anchors every image to an Indian/Hindu
  mythology art style so prompts don't drift into generic Western fantasy — keep per-shot
  prompts explicit about Indian setting/attire too (saree, dhoti, Indian temple architecture, etc.)
  as a second safeguard.
- `tools/tts_pollinations.py` generates native Hindi narration via Pollinations
  (`microsoft/mai-voice-2.1`, voice `hi-IN-Grant`, the owner's pick after comparing
  Arjun/Dhruv/Grant).
- `tools/build_shots_episode.py series/<series>/<ep>.shots` builds the full episode: per-shot
  Ken Burns zoompan video, burned-in Devanagari captions (FreeSansBold), voice+bgm mastering
  (reuses `engine/core/audio/mix_master.py`), thumbnail, and a final bitrate-capped mux under
  `MAX_MB` (default 90MB, Windsor's cap is 100MB). Flags: `--check` (voice timing only, no
  render), `--thumb` (thumbnail only). Env vars: `STORY_WORK`, `STORY_OUT`, `MIN_SECONDS`
  (default 720s — target episodes are 12-15 min / 720-900s), `MAX_MB`.
- Needs `POLLINATIONS_API_KEY` in the repo's `.env` (gitignored — never commit it) and network
  access to `gen.pollinations.ai` (must be on the session's allowed-websites list).
- Writing a new episode: aim for ~28-34 unique shots (no repeated images), vary pan styles,
  and weave in a couple of genuinely surprising/little-known facts per episode (etymology,
  trivia, real festival/ritual connections) — this is what keeps retention and makes an episode
  worth watching all the way through, not just a plot recap. Keep narration general-audience
  (not kid-specific phrasing like "बच्चों").

## Deprecated (kept for reference only, do not use for new episodes)
- `tools/build_episode.py` + `tools/EPISODE_SPEC.md` + `engine/` (explainer-video, MIT,
  github.com/doorlessai/explainer-video): the old character-rigged 2D canvas / 3D Three.js
  animation pipeline. Replaced because AI-illustrated stills + Ken Burns looked better and
  rendered far faster. `engine/player/toon3d-player.html` was a 3D experiment, explicitly
  rejected by the owner ("this is so bad, the earlier one was better") — never use it.
- `tools/tts_hi.py` (Kokoro `hm_psi` voice): replaced by `tools/tts_pollinations.py`
  (`hi-IN-Grant`) because the owner felt Kokoro's Hindi didn't sound native.
- `tools/make_short.py`, `specs/*.json`: old vertical-Short / blocky-obby content, unrelated
  to the current mythology series.

## Series
- `series/<series>/bible.json` is the per-series plan (hook, summary, cliffhanger, thumbnail
  hook per episode). `series/state.json` tracks which episode is next. These predate the new
  `.shots` pipeline — treat the prose plans as source material when writing a `.shots` file,
  not as something the build script reads directly.
- Series 1: Ramayan. Series 2 (Krishna Leela) to be started after Ramayan wraps, same pipeline.

## Upload
Daily upload to YouTube (channel: Untold Saga, Windsor account 239948) via the Windsor MCP
tools (`youtube_upload_video`), 1 upload/day, kept under both Windsor's 100MB cap and this
repo's 90MB internal cap. `uploaded.json` tracks what's already gone out, to avoid duplicates.

## Title/hook scoring (tools/yt_skills/)
From Jakeschincariol/youtube-agent-skill (MIT), used as plain local tools (no network calls,
no API key) rather than installed as Claude Code skills, since the daily upload runs as a
scheduled task rather than an interactive session:
- `tools/yt_skills/title.py --title "..." --thumb "..."` (or a file, one title per line) lints
  a title+thumbnail pairing: 60-char desktop truncation, 40-char mobile cut, thumbnail must not
  repeat the title's words, max 3 words on a thumbnail, vague-word detection, rewards a concrete
  number/name/date.
- `tools/yt_skills/hookscore.py` (+ `hooks.json`, 21 hook formulas) scores a title's *hook
  clause* (the part before " | Ep N | Untold Saga" — score that alone, the suffix dilutes the
  signal) on specificity/address/stakes/curiosity/brevity, 0-100, weighted 60% mean / 40%
  weakest property. `python3 hookscore.py --hook "..."` for one, or a file (one per line) to
  rank several candidates. Treat a low score as a reason to look again, not a high score as a
  promise — it's a heuristic, not ground truth.
- Used in the daily episode-writing step (see the scheduled task's prompt): write ~6-8 title
  candidates, score every hook clause with `hookscore.py` and every full pairing with
  `title.py`, and pick from the top-scoring ones rather than the first one that sounds fine.
- `tools/yt_skills/retention.py` reads a YouTube Studio audience-retention CSV export
  (Studio → a video → Analytics → Engagement → the retention chart → download) and names the
  hook-leak/cliff/slide and, with `--transcript`, what was being said at a cliff. Not wired into
  daily automation (no automated way to pull that CSV yet) — run it by hand once a few episodes
  have real retention data, to see what's actually losing viewers.

## Shorts (per-episode teaser, for extra monetization + funnel to the full episode)
`tools/make_short_clip.py <episode.mp4> <out.mp4>` builds a ~35-45s vertical (1080x1920)
Shorts teaser from the episode's opening hook + closing cliffhanger/CTA (reframed with a
blurred background, since every `.shots` episode always opens on the hook and ends on the
cliffhanger+subscribe CTA by construction). Burns in a "full episode - link in description"
CTA over the last 3 seconds. Uploaded the same way as the main episode (`youtube_upload_video`,
vertical + under a minute auto-classifies as a Short), title ending in "#Shorts", description's
first line pointing at the full episode's URL.
