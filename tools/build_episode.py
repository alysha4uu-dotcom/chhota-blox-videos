"""Build one series episode (expressive cartoon cast, Hindi voice hm_psi) with the explainer-video engine.

  python3 tools/build_episode.py series/ramayan/ep01.story            # voice + audio + full render + thumbnail
  python3 tools/build_episode.py series/ramayan/ep01.story --stills   # a few stills only (fast check; also synthesises the voice)
  python3 tools/build_episode.py series/ramayan/ep01.story --thumb    # redo only the thumbnail
  python3 tools/build_episode.py series/ramayan/ep01.story --check    # voice + duration check only (no render)

The story format is documented in tools/story_dsl.py. Output in $STORY_OUT (default /home/claude/out):
<id>.mp4 (1280x720, 24 fps, <= 90 MB, hm_psi voice + BGM + SFX at -14 LUFS), <id>_thumb.jpg.
Episodes must be at least MIN_SECONDS long (default 910 s = 15:10) or the build stops before rendering.
Needs node, google-chrome, ffmpeg, scipy, pip kokoro-onnx soundfile espeakng-loader pillow, and `npm install --ignore-scripts` in engine/.
"""
import json, os, subprocess, sys, wave, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ENGINE = os.path.join(REPO, "engine")
sys.path.insert(0, HERE)
import tts_hi  # noqa: E402
from story_dsl import parse_story, parse_cast  # noqa: E402

OUT = os.environ.get("STORY_OUT", "/home/claude/out")
WORK = os.environ.get("STORY_WORK", "/tmp/ep_work")
MIN_SECONDS = float(os.environ.get("MIN_SECONDS", "910"))
MAX_MB = float(os.environ.get("MAX_MB", "90"))
LEAD, TAIL, XF_END = 0.4, 0.5, 1.8
SR = 44100


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd)[:220], flush=True)
    return subprocess.run(cmd, check=True, **kw)


def read_wav(path):
    """mono float array and sample rate of a (16-bit PCM) wav"""
    with wave.open(path) as f:
        sr, n, ch = f.getframerate(), f.getnframes(), f.getnchannels()
        a = np.frombuffer(f.readframes(n), dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1: a = a.reshape(-1, ch).mean(axis=1)
    return a, sr


def envelope(wav_path):
    """mouth-opening envelope, 30 samples per second, ints 0..100"""
    a, sr = read_wav(wav_path)
    hop = sr // 30
    n = len(a) // hop
    rms = np.sqrt(np.mean(a[: n * hop].reshape(n, hop) ** 2, axis=1)) if n else np.zeros(1)
    nz = rms[rms > rms.max() * 0.05] if rms.max() > 0 else rms
    ref = np.percentile(nz, 90) if len(nz) else 1.0
    e = np.clip(rms / max(ref, 1e-6), 0, 1.0) ** 0.8
    e = np.convolve(e, [0.25, 0.5, 0.25], mode="same")
    e[e < 0.12] = 0
    return [int(round(x * 100)) for x in e]


def to44(path):
    a, sr = read_wav(path)
    if sr == SR: return a
    x = np.arange(int(len(a) * SR / sr)) * sr / SR
    return np.interp(x, np.arange(len(a)), a)


def build(spec, mode="full"):
    os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)
    sid = spec["id"]; scenes = spec["scenes"]; speed = spec.get("speed", 165)

    import hashlib
    def vpath(sc):   # cache by content so inserting or moving scenes never re-synthesises unchanged lines
        h = hashlib.sha1(f'{tts_hi.VOICE}|{speed}|{sc["text"]}'.encode("utf-8")).hexdigest()[:14]
        return f"{WORK}/v_{h}.wav"
    def voice_for(i, sc):
        w = vpath(sc)
        if not os.path.exists(w): tts_hi.speak(sc["text"], w, speed=speed)
        with wave.open(w) as f: return f.getnframes() / f.getframerate()
    t0 = time.time(); durs = []
    for i, sc in enumerate(scenes):
        durs.append(voice_for(i, sc))
        if i % 10 == 9: print(f"voice {i + 1}/{len(scenes)} ({round(time.time() - t0)} s)", flush=True)
    t = 0.0; starts = []; lens = []
    for i, d in enumerate(durs):
        ln = LEAD + d + TAIL + (XF_END if i == len(durs) - 1 else 0)
        starts.append(t); lens.append(ln); t += ln
    total = t
    chars = sum(len(s["text"]) for s in scenes)
    print(f"scenes {len(scenes)}  chars {chars}  voice {sum(durs):.1f} s  total {total:.1f} s ({int(total // 60)}:{int(total % 60):02d})", flush=True)
    if total < MIN_SECONDS:
        print(f"TOO SHORT: {MIN_SECONDS - total:.0f} s under the {MIN_SECONDS:.0f} s minimum. Add about {int((MIN_SECONDS - total) * 12.5 * 1.1)} more Hindi characters of story (more scenes), then re-run (voice is cached).", flush=True)
        if mode in ("full", "check"): sys.exit(3)
    if mode == "check": return
    thumb = spec.get("thumb")
    if thumb and isinstance(thumb.get("cast"), str): thumb["cast"] = parse_cast(thumb["cast"])
    keep = ("loc", "sky", "cast", "fx", "els", "cam", "shake", "hardcut", "focus", "text")
    ep = {"id": sid, "title": spec.get("title", sid), "total": total, "thumb": thumb, "scenes": []}
    for i, sc in enumerate(scenes):
        d = {k: sc[k] for k in keep if k in sc}
        d.update({"start": starts[i], "len": lens[i], "lead": LEAD, "voice": durs[i],
                  "env": envelope(vpath(sc)) if any(m.get("say") for m in sc.get("cast", [])) else None})
        ep["scenes"].append(d)
    tpl = open(os.environ.get("PLAYER_HTML", f"{ENGINE}/player/toon3d-player.html"), encoding="utf-8").read()
    page = f"{WORK}/{sid}.html"; open(page, "w", encoding="utf-8").write(tpl.replace("/*EPISODE_JSON*/null", json.dumps(ep, ensure_ascii=False)))
    shot = lambda prefix, spec_: run(["node", f"{ENGINE}/player/shot.mjs", page, prefix, spec_])

    def make_thumb():
        shot(f"{WORK}/thumb_raw", "thumb")
        from PIL import Image
        Image.open(f"{WORK}/thumb_raw.jpg").convert("RGB").resize((1280, 720), Image.LANCZOS).save(f"{OUT}/{sid}_thumb.jpg", quality=88)
    if mode == "stills":
        picks = ",".join(str(round(starts[i] + lens[i] * .55, 2)) for i in range(len(scenes)))
        shot(f"{OUT}/{sid}_still", picks); return
    if mode == "thumb": make_thumb(); return

    # ---- audio: narration + BGM + SFX, mastered to -14 LUFS by the engine
    n = int(total * SR) + SR; voice = np.zeros(n)
    for i, st in enumerate(starts):
        v = to44(vpath(scenes[i])); a = int((st + LEAD) * SR); voice[a:a + len(v)] += v[: n - a]
    voice *= 0.9 / max(1e-6, np.abs(voice).max())
    vw = f"{WORK}/voice_all.wav"; s16 = (voice[: int(total * SR)] * 32767).astype(np.int16)
    with wave.open(vw, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.column_stack([s16, s16]).tobytes())
    events = [{"t": round(starts[0] + .1, 2), "sfx": "chime", "gain": .7}, {"t": round(total - 4.0, 2), "sfx": "chime", "gain": .7}]
    for i, sc in enumerate(scenes):
        if sc.get("sfx"): events.append({"t": round(starts[i] + LEAD * .5, 2), "sfx": sc["sfx"], "gain": .8})
        elif sc.get("shake"): events.append({"t": round(starts[i] + LEAD * .5, 2), "sfx": "sub_drop", "gain": .8})
        elif "flash" in sc.get("fx", []): events.append({"t": round(starts[i] + LEAD * .5, 2), "sfx": "chime", "gain": .7})
    ej = f"{WORK}/events.json"; json.dump(events, open(ej, "w"))
    mix = f"{WORK}/mix.wav"
    run([sys.executable, f"{ENGINE}/core/audio/mix_master.py", "--duration", f"{total:.2f}", "--bgm", spec.get("bgm", "bento_warm"), "--bgm-gain", "0.22",
         "--events-json", ej, "--voice", vw, "--out", mix])
    if thumb: make_thumb()

    # ---- video: two halves rendered in parallel (2 CPUs), 720p
    fps = 24; frames = int(round(total * fps)); fa = (frames + 1) // 2; ta = fa / fps
    parts = [(f"{WORK}/{sid}_A.mp4", 0.0, ta), (f"{WORK}/{sid}_B.mp4", ta, total - ta)]
    procs = []
    for out_, st, du in parts:
        procs.append(subprocess.Popen(["node", f"{ENGINE}/core/render/render-video.mjs", page, "--aspect", "16:9", "--fps", str(fps), "--scale", "0.6667",
                                       "--start", f"{st:.6f}", "--duration", f"{du:.6f}", "--crf", "20", "--preset", "veryfast", "--out", out_]))
    for p in procs:
        if p.wait() != 0: sys.exit("render failed")
    lst = f"{WORK}/concat.txt"; open(lst, "w").write("".join(f"file '{o}'\n" for o, _, _ in parts))
    raw = f"{WORK}/{sid}_raw.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", raw])
    final = f"{OUT}/{sid}.mp4"
    vk = int((MAX_MB * 0.97 * 8e6 / total - 64000) / 1000)      # video kbit/s that fits the size cap with 64 kbit/s audio
    for rate in (min(vk, 900), int(min(vk, 900) * .85), int(min(vk, 900) * .7)):
        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "26",
             "-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", "-ac", "2", "-shortest", "-movflags", "+faststart", final])
        mb = os.path.getsize(final) / 1e6; print("size MB", round(mb, 1), "maxrate", rate, flush=True)
        if mb <= MAX_MB: break
    print("done", final, round(total, 1), flush=True)


if __name__ == "__main__":
    a = sys.argv
    path = a[1]
    spec = parse_story(path) if path.endswith(".story") else json.load(open(path, encoding="utf-8"))
    mode = "stills" if "--stills" in a else "thumb" if "--thumb" in a else "check" if "--check" in a else "full"
    build(spec, mode)
