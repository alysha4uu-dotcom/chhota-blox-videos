# Untold Saga

Hindi mythology storytelling videos (16:9, ~12-15 min), made automatically: AI-illustrated
scenes with Ken Burns pan/zoom, native Hindi narration (audio-only, no on-screen captions —
owner's explicit instruction, Dec 23), uploaded daily to YouTube.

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
- `tools/tts_pollinations.py` generates native Hindi narration via Pollinations' Microsoft
  MAI-Voice-2.1 (`hi-IN-Grant` voice). Used until Dec 23, dropped for Kokoro (`tools/tts_hi.py`,
  local/offline) when the keyed endpoint started 402'ing, then switched *back* on Dec 26 once the
  key was funded again: the owner compared fresh Kokoro vs. MAI-Voice-2.1 samples directly and
  Kokoro's Hindi output sounded fast and "stretchy" no matter how its speed knob was tuned — a
  model-quality ceiling, not something fixable — so this real multilingual voice is the one to
  keep. `tools/tts_hi.py` is kept for reference/fallback only; `build_shots_episode.py` imports
  `tts_pollinations`.
  Needs `POLLINATIONS_API_KEY` in `.env`, same key as the image gateway.
  Its `sanitize()` fixes real gibberish found by testing on Dec 26, so don't bypass it: "..."
  caused a multi-second dead pause (collapsed to "."); the Hindi danda "।"/"॥" itself confused the
  model's text normalizer and produced junk audio (converted to "."); and a comma joining two long
  clauses in one sentence ("X hai, Y hai.") reliably produced gibberish and mangled nearby words,
  while a short list-style comma ("sat, raj aur tam") was fine — telling the two apart reliably
  wasn't worth the risk, so every comma is converted to a period. When writing new `.shots`
  narration, still prefer short sentences over long comma-joined ones in the first place, and
  never write a bare "ॐ" (it's spelled out as "ओम" automatically, but plain text reads cleaner).
- `tools/build_shots_episode.py series/<series>/<ep>.shots` builds the full episode: per-shot
  Ken Burns zoompan video, voice+bgm mastering (reuses `engine/core/audio/mix_master.py`),
  thumbnail, and a final bitrate-capped mux under `MAX_MB` (default 90MB, Windsor's cap is
  100MB). No burned-in captions — audio-only Hindi narration (owner's explicit instruction,
  Dec 23; the caption-chunking/overlay code is unused by design, do not re-enable it). Flags:
  `--check` (voice timing only, no render), `--thumb` (thumbnail only). Env vars: `STORY_WORK`,
  `STORY_OUT`, `MIN_SECONDS` (default 720s — target episodes are 12-15 min / 720-900s), `MAX_MB`.
- `tools/image_pollinations.py` tries the keyed `gen.pollinations.ai/image` gateway first (fast,
  high quality) and falls back to the free, anonymous `image.pollinations.ai` endpoint only on a
  confirmed `INSUFFICIENT_BALANCE` 402 (not on every transient error — that fallback is slow and
  rate-limited per shared network IP). Needs `POLLINATIONS_API_KEY` in the repo's `.env`
  (gitignored — never commit it) and network access to `gen.pollinations.ai`/`image.pollinations.ai`
  (must be on the session's allowed-websites list). On a fresh `INSUFFICIENT_BALANCE` 402, check
  https://enter.pollinations.ai/quests for a newly-claimable quest before concluding the free
  fallback is the only option — quest credit has repeatedly been the fastest fix.
- Writing a new episode: aim for ~28-34 unique shots (no repeated images), vary pan styles,
  and weave in a couple of genuinely surprising/little-known facts per episode (etymology,
  trivia, real festival/ritual connections) — this is what keeps retention and makes an episode
  worth watching all the way through, not just a plot recap. Keep narration general-audience
  (not kid-specific phrasing like "बच्चों").
- **The first 5 seconds (shot 1's hook line) and the thumbnail decide whether anyone clicks or
  watches past the intro — give both real craft time, not a boilerplate fill-in.**
  - Hook (shot 1's narration, `hook_hi` in a bible.json): must create a real, specific,
    unanswered question or surprising claim unique to *this* episode — never generic
    scene-setting ("एक समय की बात है...") or a greeting. Test before finalizing: would a
    stranger scrolling past actually stop on this line? If the hook could be pasted onto a
    different episode unchanged, it isn't specific enough — rewrite it.
  - Thumbnail: give it its own `#thumb {"image": "...", "hook": "...", "sub": "...", "badge":
    "..."}` directive in the `.shots` file (see `tools/shots_dsl.py`) — don't let it default to
    reusing shot 1's image. Write a dedicated prompt for the single most visually striking,
    specific moment in the episode (clear subject, strong contrast/lighting, an unusual or
    eerie-but-not-grotesque detail), not a generic "serene deity in a temple" scene a viewer
    couldn't tell apart from any other episode's. Pair it with a punchy two-line `hook` (max 14
    characters/line — `tools/build_shots_episode.py`'s `make_thumb()` keeps the top 300px clear
    for it) and, where it earns its place, a one-line `sub` or `badge`.

## Deprecated (kept for reference only, do not use for new episodes)
- `tools/build_episode.py` + `tools/EPISODE_SPEC.md` + `engine/` (explainer-video, MIT,
  github.com/doorlessai/explainer-video): the old character-rigged 2D canvas / 3D Three.js
  animation pipeline. Replaced because AI-illustrated stills + Ken Burns looked better and
  rendered far faster. `engine/player/toon3d-player.html` was a 3D experiment, explicitly
  rejected by the owner ("this is so bad, the earlier one was better") — never use it.
- `tools/tts_hi.py` (Kokoro `hm_psi`/`hm_omega`, local/offline/free): used from Dec 23 (when the
  keyed Pollinations TTS endpoint was 402'ing) through ep01. Replaced back by
  `tools/tts_pollinations.py` (`hi-IN-Grant`) on Dec 26 once the key was funded again — Kokoro's
  Hindi output sounded fast/stretchy at any speed setting, a model-quality ceiling rather than a
  tuning problem, confirmed by the owner comparing samples directly. Kept here for reference only;
  don't switch back to it without a real quality fix, not just a balance/convenience reason.
- `tools/make_short.py`, `specs/*.json`: old vertical-Short / blocky-obby content, unrelated
  to the current mythology series.

## Series
- `series/<series>/bible.json` is the per-series plan (hook, summary, cliffhanger, thumbnail
  hook per episode). `series/state.json` tracks which episode is next. These predate the new
  `.shots` pipeline — treat the prose plans as source material when writing a `.shots` file,
  not as something the build script reads directly.
- Series 1: Ramayan (episodes 1-2 only — stopped there; see below). Series 2: Shiva Rahasya
  (`shiva_rahasya`), started Dec 24 at the owner's request, since Ramayan and the
  previously-planned Krishna Leela are both extremely common ground for Hindi mythology
  channels and hard to stand out with. Shiva Rahasya instead covers Shiva's stranger,
  lesser-known stories (Sati/Shakti Peeth origins, Kamadahan, the bizarre wedding procession,
  Bhasmasura, Andhakasura/Kali's origin, the Jyotirlinga mysteries, Rudraksha's origin, etc.) —
  same visual/voice pipeline, but a better fit for an "untold" angle and genuinely less
  saturated. `bible.json`'s `next_series` field still names what to start once a series'
  30 episodes are done; update it when another switch is decided.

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
