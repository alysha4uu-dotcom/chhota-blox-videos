# Chhota Blox Gamer videos

Hindi blocky obby Shorts and mythology story videos, made automatically.

- `tools/make_short.py` builds a vertical Short from a JSON spec in `specs/`.
- `tools/story_video.py` builds a 16:9 ~5 minute narrated story from a JSON spec (`specs/story_*.json`).
- `tools/tts_hi.py` is the Hindi voice (Kokoro neural voice, downloaded once from GitHub releases; espeak fallback).
  Needs `pip install --break-system-packages kokoro-onnx soundfile espeakng-loader` and ffmpeg.
- `videos/` holds finished videos. YouTube pulls them from the raw links.

## Series (30-part continuing stories, different animation style per series)
- `series/<series>/bible.json` is the plan for all 30 episodes (hook, summary, cliffhanger, thumbnail hook). `series/state.json` says which episode is next.
- `tools/build_episode.py` + `tools/EPISODE_SPEC.md` build an episode (1920x1080, hm_psi Hindi voice, captions, thumbnail) with the explainer-video engine in `engine/`
  (MIT, github.com/doorlessai/explainer-video). Needs `npm install --ignore-scripts` inside `engine/` and google-chrome + ffmpeg.
- Series 1: Ramayan, paper-cut storybook style. Series 2 (Krishna Leela) needs a different animation style and is chosen by the owner after episode 30.
