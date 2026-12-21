"""Build one series episode with the explainer-video engine (paper-cut storybook player).

  python3 tools/build_episode.py series/ramayan/ep01.json            # full render + thumbnail
  python3 tools/build_episode.py series/ramayan/ep01.json --stills   # a few stills only (fast check, no video)
  python3 tools/build_episode.py series/ramayan/ep01.json --thumb    # redo only the thumbnail (voice is cached)

Output (in $STORY_OUT, default /home/claude/out): <id>.mp4 (<= 70 MB, 1920x1080, 24 fps, hm_psi Hindi voice),
<id>_thumb.jpg (1280x720). Needs: node + google-chrome, ffmpeg, pip kokoro-onnx soundfile espeakng-loader pillow,
and `npm install --ignore-scripts` inside engine/ (installs three + playwright-core).
"""
import json, os, subprocess, sys, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ENGINE = os.path.join(REPO, "engine")
sys.path.insert(0, HERE)
import tts_hi  # noqa: E402
from story_video import drone, bell, to44, SR  # noqa: E402

OUT = os.environ.get("STORY_OUT", "/home/claude/out")
WORK = os.environ.get("STORY_WORK", "/tmp/ep_work")
LEAD, TAIL, XF_END = 0.45, 0.65, 1.8


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd)[:200], flush=True)
    return subprocess.run(cmd, check=True, **kw)


def build(spec, stills_only=False, thumb_only=False):
    os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)
    sid = spec["id"]; scenes = spec["scenes"]
    def voice_for(i, sc):   # reuse the cached wav when text, speed and voice are unchanged
        w, key = f"{WORK}/v{i}.wav", f"{WORK}/v{i}.key"; k = f'{tts_hi.VOICE}|{spec.get("speed", 172)}|{sc["text"]}'
        if os.path.exists(w) and os.path.exists(key) and open(key, encoding="utf-8").read() == k:
            with wave.open(w) as f: return f.getnframes() / f.getframerate()
        d = tts_hi.speak(sc["text"], w, speed=spec.get("speed", 172)); open(key, "w", encoding="utf-8").write(k); return d
    durs = [voice_for(i, sc) for i, sc in enumerate(scenes)]
    t = 0.0; starts = []; lens = []
    for i, d in enumerate(durs):
        ln = LEAD + d + TAIL + (XF_END if i == len(durs) - 1 else 0)
        starts.append(t); lens.append(ln); t += ln
    total = t
    print("voice seconds", round(sum(durs), 1), "total", round(total, 1), flush=True)
    ep = {"id": sid, "title": spec.get("title", sid), "total": total, "thumb": spec.get("thumb"),
          "scenes": [{"start": starts[i], "len": lens[i], "lead": LEAD, "voice": durs[i], "text": sc["text"],
                      "sky": sc.get("sky", "day"), "els": sc.get("els", []), "cam": sc.get("cam")} for i, sc in enumerate(scenes)]}
    tpl = open(f"{ENGINE}/player/story-player.html", encoding="utf-8").read()
    html = tpl.replace("/*EPISODE_JSON*/null", json.dumps(ep, ensure_ascii=False))
    page = f"{WORK}/{sid}.html"; open(page, "w", encoding="utf-8").write(html)

    # stills of every scene, middle moment
    shot = lambda prefix, spec_: run(["node", f"{ENGINE}/player/shot.mjs", page, prefix, spec_])
    if stills_only:
        picks = ",".join(str(round(starts[i] + lens[i] * .55, 2)) for i in range(len(scenes)))
        shot(f"{OUT}/{sid}_still", picks); return

    if thumb_only:
        shot(f"{WORK}/thumb_raw", "thumb")
        from PIL import Image
        Image.open(f"{WORK}/thumb_raw.jpg").convert("RGB").resize((1280, 720), Image.LANCZOS).save(f"{OUT}/{sid}_thumb.jpg", quality=88); return

    # audio: voice + soft drone + bell
    n = int(total * SR) + SR; voice = np.zeros(n)
    for i, st in enumerate(starts):
        v = to44(f"{WORK}/v{i}.wav"); a = int((st + LEAD) * SR); voice[a:a + len(v)] += v[: n - a]
    voice *= 0.85 / max(1e-6, np.abs(voice).max())
    mus = np.zeros(n); dr = drone(total); mus[: len(dr)] += dr * 0.8
    b = bell(); mus[: len(b)] += b; e = int((total - 3.5) * SR); mus[e:e + len(b)] += b[: n - e]
    mix = np.clip((voice + mus) / max(1.0, np.abs(voice + mus).max()) * 0.95, -1, 1)
    wavp = f"{WORK}/mix.wav"
    with wave.open(wavp, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); s16 = (mix[: int(total * SR)] * 32767).astype(np.int16)
        w.writeframes(np.column_stack([s16, s16]).tobytes())

    # thumbnail
    if spec.get("thumb"):
        shot(f"{WORK}/thumb_raw", "thumb")
        from PIL import Image
        Image.open(f"{WORK}/thumb_raw.jpg").convert("RGB").resize((1280, 720), Image.LANCZOS).save(f"{OUT}/{sid}_thumb.jpg", quality=88)

    # video
    raw = f"{WORK}/{sid}_raw.mp4"
    run(["node", f"{ENGINE}/core/render/render-video.mjs", page, "--aspect", "16:9", "--fps", "24", "--audio", wavp, "--out", raw])
    # shrink to fit the 100 MB upload limit of the YouTube connector
    final = f"{OUT}/{sid}.mp4"
    for crf in (28, 30, 32, 34):
        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-maxrate", "1500k",
             "-bufsize", "3000k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", final])
        mb = os.path.getsize(final) / 1e6; print("size MB", round(mb, 1), "crf", crf, flush=True)
        if mb <= 70: break
    print("done", final, round(total, 1), flush=True)


if __name__ == "__main__":
    build(json.load(open(sys.argv[1], encoding="utf-8")), stills_only="--stills" in sys.argv, thumb_only="--thumb" in sys.argv)
