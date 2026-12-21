# Chhota Blox Gamer videos

Hindi blocky obby Shorts and mythology story videos, made automatically.

- `tools/make_short.py` builds a vertical Short from a JSON spec in `specs/`.
- `tools/story_video.py` builds a 16:9 ~5 minute narrated story from a JSON spec (`specs/story_*.json`).
- `tools/tts_hi.py` is the Hindi voice (Kokoro neural voice, downloaded once from GitHub releases; espeak fallback).
  Needs `pip install --break-system-packages kokoro-onnx soundfile espeakng-loader` and ffmpeg.
- `videos/` holds finished videos. YouTube pulls them from the raw links.
