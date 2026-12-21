"""Build one "Secrets of the World & Universe" documentary episode (dark mystery-dossier visuals,
deep male Hindi voice hm_omega) with the explainer-video engine.

  python3 tools/build_secrets_episode.py series/secrets/ep01.sdsl            # voice + audio + full render + thumbnail
  python3 tools/build_secrets_episode.py series/secrets/ep01.sdsl --stills   # a few stills only (fast check; also synthesises the voice)
  python3 tools/build_secrets_episode.py series/secrets/ep01.sdsl --thumb    # redo only the thumbnail
  python3 tools/build_secrets_episode.py series/secrets/ep01.sdsl --check    # voice + duration check only (no render)

The script format is documented in tools/secrets_dsl.py. Output in $STORY_OUT (default /home/claude/out):
<id>.mp4 (1280x720, 24 fps, <= 90 MB, hm_omega voice + BGM + SFX at -14 LUFS), <id>_thumb.jpg.
Episodes must be at least MIN_SECONDS long (default 910 s = 15:10) or the build stops before rendering.
Needs node, google-chrome, ffmpeg, scipy, pip kokoro-onnx soundfile espeakng-loader pillow, and `npm install --ignore-scripts` in engine/.
"""
import json, os, subprocess, sys, wave, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ENGINE = os.path.join(REPO, "engine")
sys.path.insert(0, HERE)
os.environ.setdefault("KOKORO_VOICE", "hm_omega")  # deep male narrator, distinct from the Ramayan series' hm_psi
import tts_hi  # noqa: E402
from secrets_dsl import parse_story  # noqa: E402

OUT = os.environ.get("STORY_OUT", "/home/claude/out")
WORK = os.environ.get("STORY_WORK", "/tmp/secrets_work")
MIN_SECONDS = float(os.environ.get("MIN_SECONDS", "910"))
MAX_MB = float(os.environ.get("MAX_MB", "90"))
LEAD, TAIL, XF_END = 0.35, 0.45, 1.8
SR = 44100


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd)[:220], flush=True)
    return subprocess.run(cmd, check=True, **kw)


def read_wav(path):
    with wave.open(path) as f:
        sr, n, ch = f.getframerate(), f.getnframes(), f.getnchannels()
        a = np.frombuffer(f.readframes(n), dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1: a = a.reshape(-1, ch).mean(axis=1)
    return a, sr


def to44(path):
    a, sr = read_wav(path)
    if sr == SR: return a
    x = np.arange(int(len(a) * SR / sr)) * sr / SR
    return np.interp(x, np.arange(len(a)), a)


def build(spec, mode="full"):
    os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)
    sid = spec["id"]; scenes = spec["scenes"]; speed = spec.get("speed", 178)

    import hashlib
    def vpath(sc):
        h = hashlib.sha1(f'{tts_hi.VOICE}|{speed}|{sc["text"]}'.encode("utf-8")).hexdigest()[:14]
        return f"{WORK}/v_{h}.wav"
    def voice_for(sc):
        w = vpath(sc)
        if not os.path.exists(w): tts_hi.speak(sc["text"], w, speed=speed)
        with wave.open(w) as f: return f.getnframes() / f.getframerate()
    t0 = time.time(); durs = []
    for i, sc in enumerate(scenes):
        durs.append(voice_for(sc))
        if i % 10 == 9: print(f"voice {i + 1}/{len(scenes)} ({round(time.time() - t0)} s)", flush=True)
    t = 0.0; starts = []; lens = []
    for i, d in enumerate(durs):
        ln = LEAD + d + TAIL + (XF_END if i == len(durs) - 1 else 0)
        starts.append(t); lens.append(ln); t += ln
    total = t
    chars = sum(len(s["text"]) for s in scenes)
    print(f"scenes {len(scenes)}  chars {chars}  voice {sum(durs):.1f} s  total {total:.1f} s ({int(total // 60)}:{int(total % 60):02d})", flush=True)
    if total < MIN_SECONDS:
        print(f"TOO SHORT: {MIN_SECONDS - total:.0f} s under the {MIN_SECONDS:.0f} s minimum. Add about {int((MIN_SECONDS - total) * 12.5 * 1.1)} more Hindi characters of script (more scenes), then re-run (voice is cached).", flush=True)
        if mode in ("full", "check"): sys.exit(3)
    if mode == "check": return
    thumb = spec.get("thumb")
    ep = {"id": sid, "title": spec.get("title", sid), "total": total, "thumb": thumb, "scenes": []}
    for i, sc in enumerate(scenes):
        d = dict(sc)
        d.update({"start": starts[i], "len": lens[i], "lead": LEAD, "voice": durs[i]})
        ep["scenes"].append(d)
    tpl = open(f"{ENGINE}/player/secrets-player.html", encoding="utf-8").read()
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

    n = int(total * SR) + SR; voice = np.zeros(n)
    for i, st in enumerate(starts):
        v = to44(vpath(scenes[i])); a = int((st + LEAD) * SR); voice[a:a + len(v)] += v[: n - a]
    voice *= 0.9 / max(1e-6, np.abs(voice).max())
    vw = f"{WORK}/voice_all.wav"; s16 = (voice[: int(total * SR)] * 32767).astype(np.int16)
    with wave.open(vw, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.column_stack([s16, s16]).tobytes())
    events = [{"t": round(starts[0] + .1, 2), "sfx": "riser", "gain": .6}, {"t": round(total - 4.0, 2), "sfx": "chime", "gain": .6}]
    for i, sc in enumerate(scenes):
        if sc.get("sfx"): events.append({"t": round(starts[i] + LEAD * .5, 2), "sfx": sc["sfx"], "gain": .7})
        elif sc.get("shake"): events.append({"t": round(starts[i] + LEAD * .5, 2), "sfx": "sub_drop", "gain": .75})
        elif "flash" in sc.get("fx", []): events.append({"t": round(starts[i] + LEAD * .5, 2), "sfx": "stamp", "gain": .6})
    ej = f"{WORK}/events.json"; json.dump(events, open(ej, "w"))
    mix = f"{WORK}/mix.wav"
    run([sys.executable, f"{ENGINE}/core/audio/mix_master.py", "--duration", f"{total:.2f}", "--bgm", spec.get("bgm", "minimal_pad"), "--bgm-gain", "0.20",
         "--events-json", ej, "--voice", vw, "--out", mix])
    if thumb: make_thumb()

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
    vk = int((MAX_MB * 0.97 * 8e6 / total - 64000) / 1000)
    for rate in (min(vk, 900), int(min(vk, 900) * .85), int(min(vk, 900) * .7)):
        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "26",
             "-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", "-ac", "2", "-shortest", "-movflags", "+faststart", final])
        mb = os.path.getsize(final) / 1e6; print("size MB", round(mb, 1), "maxrate", rate, flush=True)
        if mb <= MAX_MB: break
    print("done", final, round(total, 1), flush=True)


if __name__ == "__main__":
    a = sys.argv
    path = a[1]
    spec = parse_story(path) if path.endswith(".sdsl") else json.load(open(path, encoding="utf-8"))
    mode = "stills" if "--stills" in a else "thumb" if "--thumb" in a else "check" if "--check" in a else "full"
    build(spec, mode)
