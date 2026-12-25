"""Build one episode (illustrated stills + Ken Burns pan/zoom, native Hindi voice) from a .shots file.

  python3 tools/build_shots_episode.py series/ramayan/ep01.shots            # full build
  python3 tools/build_shots_episode.py series/ramayan/ep01.shots --check    # voice + duration check only
  python3 tools/build_shots_episode.py series/ramayan/ep01.shots --thumb    # redo only the thumbnail

Pipeline: each shot = one AI-illustrated image (gen.pollinations.ai, Flux, keyed -- see
tools/image_pollinations.py) held under a Ken Burns pan/zoom for as long as its narration lines
take to speak (native Hindi voice via Pollinations' Microsoft MAI-Voice-2.1 -- see
tools/tts_pollinations.py). No burned-in captions/subtitles (owner's explicit instruction, Dec 23
-- the Hindi narration is audio-only, nothing is drawn over the picture). No character rigging, no
headless Chrome -- just ffmpeg.

Voice: Microsoft MAI-Voice-2.1 via Pollinations (tools/tts_pollinations.py), voice hi-IN-Grant.
Used Kokoro (local/offline, tools/tts_hi.py, still here, no longer used by this script) from
Dec 23 to ep01 while the keyed Pollinations endpoints were 402'ing -- but once the account's key
was funded again (Dec 26) the owner compared Kokoro's hm_psi/hm_omega against this voice directly
and asked to switch: Kokoro's Hindi output sounded fast and "stretchy" regardless of its own speed
setting, which turned out to be a model-quality ceiling, not something tunable, whereas this real
multilingual voice paces naturally on its own. See tools/tts_pollinations.py's docstring for the
text-sanitization rules this voice needs (ellipsis, danda, clause-joining commas all caused
gibberish in testing and are now handled automatically) -- don't revert this switch back to Kokoro
without re-reading that reasoning.

Images: tools/image_pollinations.py briefly moved off the keyed gen.pollinations.ai gateway on
Dec 23 (same 402s, same day) to a free anonymous fallback, but that fallback is rate-limited per
shared network IP and proved too slow/unreliable in this sandbox. The owner then checked the
Pollinations dashboard directly and found the existing key's budget listed as "Unlimited", not
exhausted -- re-tested and both the image and TTS keyed endpoints worked cleanly. So the 402s were
a transient blip, not a dead account, and images are back on the keyed gateway. See the full
timeline in tools/image_pollinations.py's own docstring before assuming a future 402 means the
same thing.

Needs: ffmpeg, Pillow, numpy, network access to gen.pollinations.ai, POLLINATIONS_API_KEY in the
environment (see .env) -- this now covers both images and voice, so a single funded/quest-credited
key drives the whole episode.
"""
import json, os, subprocess, sys, wave, time, hashlib, textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ENGINE = os.path.join(REPO, "engine")
sys.path.insert(0, HERE)
import tts_pollinations as tts  # noqa: E402  (Microsoft MAI-Voice-2.1, native Hindi -- see module docstring)
import image_pollinations as imggen  # noqa: E402
from shots_dsl import parse_shots  # noqa: E402

# load .env (POLLINATIONS_API_KEY) without extra deps
_env_path = os.path.join(REPO, ".env")
if os.path.exists(_env_path):
    for _line in open(_env_path, encoding="utf-8"):
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            k, v = _line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

OUT = os.environ.get("STORY_OUT", "/home/claude/out")
WORK = os.environ.get("STORY_WORK", "/tmp/ep_work")
IMG_CACHE = os.path.join(WORK, "images")
MIN_SECONDS = float(os.environ.get("MIN_SECONDS", "720"))  # owner's target: 12-15 min (720-900s) episodes
MAX_MB = float(os.environ.get("MAX_MB", "90"))
LEAD, TAIL = 0.35, 0.45
SR = 44100
FPS = 24
W, H = 1280, 720
FONT_PATH = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"

PAN_STYLES = ["in", "out", "left", "right"]


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd)[:220], flush=True)
    return subprocess.run(cmd, check=True, **kw)


def read_wav(path):
    with wave.open(path) as f:
        sr, n, ch = f.getframerate(), f.getnframes(), f.getnchannels()
        a = np.frombuffer(f.readframes(n), dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, sr


def to44(path):
    a, sr = read_wav(path)
    if sr == SR:
        return a
    x = np.arange(int(len(a) * SR / sr)) * sr / SR
    return np.interp(x, np.arange(len(a)), a)


# ---------------------------------------------------------------- captions
def wrap_text(draw, font, text, maxw):
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if draw.textlength(test, font=font) > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def chunks_of(text, voice_dur, lead=LEAD):
    """Split one narration line into ~4-word caption chunks, timed proportionally (shot-local seconds)."""
    words = text.split(" ")
    groups = [" ".join(words[k:k + 4]) for k in range(0, len(words), 4)] or [text]
    wts = [max(1, len(g)) for g in groups]
    tw = sum(wts)
    t0 = lead
    out = []
    for i, g in enumerate(groups):
        dd = voice_dur * wts[i] / tw
        b = t0 + dd + (0.25 if i == len(groups) - 1 else 0)
        out.append({"a": t0, "b": b, "text": g})
        t0 += dd
    return out


def caption_png(text, path):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT_PATH, 34)
    lines = wrap_text(d, font, text, W * 0.8)
    lh = 44
    hgt = len(lines) * lh + 20
    y0 = int(H * 0.86) - hgt
    # simple 3-band gradient dark box behind the text
    for i, (y_from, y_to, a) in enumerate([(y0 - 20, y0 + hgt * 0.4, 110), (y0 + hgt * 0.4, H, 165)]):
        d.rectangle([0, y_from, W, y_to], fill=(10, 5, 20, a))
    for i, ln in enumerate(lines):
        y = y0 + 10 + lh * i
        w = d.textlength(ln, font=font)
        x = (W - w) / 2
        d.text((x, y), ln, font=font, fill=(255, 249, 230, 255), stroke_width=3, stroke_fill=(15, 8, 20, 255))
    img.save(path)
    return path


# ---------------------------------------------------------------- Ken Burns shot render
def zoompan_expr(pan, frames):
    """Returns (z, x, y) expressions for ffmpeg zoompan, source pre-scaled to 2x W/H."""
    d = frames
    if pan == "in":
        z = f"min(zoom+{0.35 / d:.6f},1.35)"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif pan == "out":
        z = f"if(eq(on,0),1.35,max(zoom-{0.35 / d:.6f},1.0))"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif pan == "left":
        z = "1.18"
        x = f"(iw-iw/zoom)*(1-on/{max(d - 1, 1)})"
        y = "ih/2-(ih/zoom/2)"
    else:  # right
        z = "1.18"
        x = f"(iw-iw/zoom)*(on/{max(d - 1, 1)})"
        y = "ih/2-(ih/zoom/2)"
    return z, x, y


def render_shot(shot_idx, image_path, duration, pan, line_chunks, out_path):
    """line_chunks: list of (chunk_dict, shot-local a/b seconds) -> render caption pngs, build one
    ffmpeg call: scale up -> zoompan (Ken Burns) -> overlay each caption chunk in its time window."""
    frames = max(1, int(round(duration * FPS)))
    z, x, y = zoompan_expr(pan, frames)
    caps = []
    for i, ch in enumerate(line_chunks):
        p = os.path.join(WORK, f"cap_{shot_idx:03d}_{i:02d}.png")
        caption_png(ch["text"], p)
        caps.append((p, ch["a"], ch["b"]))

    inputs = ["-loop", "1", "-t", f"{duration:.3f}", "-i", image_path]
    for p, _, _ in caps:
        inputs += ["-loop", "1", "-t", f"{duration:.3f}", "-i", p]

    filt = [f"[0:v]scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
            f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={W}x{H}:fps={FPS},format=yuv420p[base]"]
    label = "base"
    for i, (_, a, b) in enumerate(caps):
        nxt = f"v{i}"
        filt.append(f"[{label}][{i+1}:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[{nxt}]")
        label = nxt
    filter_complex = ";".join(filt)

    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + [
        "-filter_complex", filter_complex, "-map", f"[{label}]",
        "-t", f"{duration:.3f}", "-r", str(FPS), "-pix_fmt", "yuv420p", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "20", out_path]
    run(cmd)
    return out_path


# ---------------------------------------------------------------- thumbnail
def make_thumb(spec, sid):
    thumb = spec.get("thumb") or {}
    prompt = thumb.get("image") or (spec["shots"][0]["image"] if spec["shots"] else "epic mythology scene")
    img_path = imggen.cache_path(IMG_CACHE, prompt, W, H, 7)
    imggen.fetch_image(prompt, img_path, width=W, height=H, seed=7)
    img = Image.open(img_path).convert("RGB").resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, H], fill=(0, 0, 0, 0))
    hook = thumb.get("hook", "")
    if hook:
        font = ImageFont.truetype(FONT_PATH, 56)
        for i, ln in enumerate(hook.split("\n")):
            y = 40 + i * 66
            d.text((30, y), ln, font=font, fill=(255, 225, 74, 255), stroke_width=9, stroke_fill=(20, 8, 12, 255))
    sub = thumb.get("sub")
    if sub:
        font = ImageFont.truetype(FONT_PATH, 30)
        tw = d.textlength(sub, font=font) + 44
        d.polygon([(0, 335), (tw + 16, 335), (tw, 375), (0, 375)], fill=(214, 50, 43, 255))
        d.text((20, 345), sub, font=font, fill=(255, 255, 255, 255))
    badge = thumb.get("badge")
    if badge:
        font = ImageFont.truetype(FONT_PATH, 30)
        bw = d.textlength(badge, font=font) + 40
        bx, by = W - bw - 30, 30
        d.rounded_rectangle([bx, by, bx + bw, by + 48], radius=12, fill=(255, 225, 74, 255), outline=(214, 50, 43, 255), width=4)
        d.text((bx + 20, by + 10), badge, font=font, fill=(192, 40, 31, 255))
    img.save(f"{OUT}/{sid}_thumb.jpg", quality=90)


# ---------------------------------------------------------------- main build
def build(spec, mode="full"):
    os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True); os.makedirs(IMG_CACHE, exist_ok=True)
    sid = spec["id"]
    tts.VOICE = spec.get("voice", tts.VOICE)

    def vpath(text):
        h = hashlib.sha1(f"{tts.VOICE}|{text}".encode("utf-8")).hexdigest()[:14]
        return f"{WORK}/v_{h}.wav"

    # ---- voice: synth every line, track per-shot grouping
    t0 = time.time(); n_lines = sum(len(s["lines"]) for s in spec["shots"])
    line_meta = []  # list of dicts: shot_idx, text, dur, g_start (global), s_start (shot-local)
    g_t = 0.0
    done = 0
    for si, shot in enumerate(spec["shots"]):
        shot_g_start = g_t
        s_t = 0.0
        for text in shot["lines"]:
            w = vpath(text)
            if not os.path.exists(w):
                tts.speak(text, w)
            with wave.open(w) as f:
                dur = f.getnframes() / f.getframerate()
            ln = LEAD + dur + TAIL
            line_meta.append({"shot": si, "text": text, "wav": w, "dur": dur,
                               "g_start": g_t, "s_start": s_t, "len": ln})
            g_t += ln; s_t += ln
            done += 1
            if done % 10 == 0:
                print(f"voice {done}/{n_lines} ({round(time.time() - t0)} s)", flush=True)
        shot["g_start"], shot["s_len"] = shot_g_start, s_t
    total = g_t + 1.0  # small tail pad
    chars = sum(len(s) for sh in spec["shots"] for s in sh["lines"])
    print(f"shots {len(spec['shots'])}  lines {n_lines}  chars {chars}  voice {g_t:.1f} s  total {total:.1f} s "
          f"({int(total // 60)}:{int(total % 60):02d})", flush=True)
    if total < MIN_SECONDS:
        print(f"TOO SHORT: {MIN_SECONDS - total:.0f} s under the {MIN_SECONDS:.0f} s minimum.", flush=True)
        if mode in ("full", "check"):
            sys.exit(3)
    if mode == "check":
        return
    if mode == "thumb":
        make_thumb(spec, sid); return

    make_thumb(spec, sid)

    # ---- images: one per shot, cached by prompt
    for si, shot in enumerate(spec["shots"]):
        p = imggen.cache_path(IMG_CACHE, shot["image"], W, H, si + 1)
        imggen.fetch_image(shot["image"], p, width=W, height=H, seed=si + 1)
        shot["image_path"] = p
        print(f"image {si + 1}/{len(spec['shots'])}", flush=True)

    # ---- master voice track + bgm/sfx mix (same mastering engine as the old pipeline)
    n = int(total * SR) + SR
    voice = np.zeros(n)
    for lm in line_meta:
        v = to44(lm["wav"]); a = int((lm["g_start"] + LEAD) * SR)
        voice[a:a + len(v)] += v[: n - a]
    voice *= 0.9 / max(1e-6, np.abs(voice).max())
    vw = f"{WORK}/voice_all.wav"; s16 = (voice[: int(total * SR)] * 32767).astype(np.int16)
    with wave.open(vw, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.column_stack([s16, s16]).tobytes())
    events = [{"t": round(line_meta[0]["g_start"] + .1, 2), "sfx": "chime", "gain": .7},
              {"t": round(total - 4.0, 2), "sfx": "chime", "gain": .7}]
    ej = f"{WORK}/events.json"; json.dump(events, open(ej, "w"))
    mix = f"{WORK}/mix.wav"
    run([sys.executable, f"{ENGINE}/core/audio/mix_master.py", "--duration", f"{total:.2f}", "--bgm", spec.get("bgm", "bento_warm"),
         "--bgm-gain", "0.22", "--events-json", ej, "--voice", vw, "--out", mix])

    # ---- video: one Ken Burns clip per shot, concatenated
    # No burned-in captions (owner's explicit instruction, Dec 23) -- chunks stays empty so
    # render_shot overlays nothing; chunks_of()/caption_png() are kept in the file but unused.
    shot_files = []
    for si, shot in enumerate(spec["shots"]):
        chunks = []
        pan = shot["pan"] or PAN_STYLES[si % len(PAN_STYLES)]
        out_p = f"{WORK}/shot_{si:03d}.mp4"
        if not (os.path.exists(out_p) and os.path.getsize(out_p) > 0):
            render_shot(si, shot["image_path"], shot["s_len"], pan, chunks, out_p)
        shot_files.append(out_p)
        print(f"shot {si + 1}/{len(spec['shots'])} rendered ({shot['s_len']:.1f}s)", flush=True)

    lst = f"{WORK}/concat.txt"; open(lst, "w").write("".join(f"file '{o}'\n" for o in shot_files))
    raw = f"{WORK}/{sid}_raw.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", raw])

    final = f"{OUT}/{sid}.mp4"
    vk = int((MAX_MB * 0.97 * 8e6 / total - 64000) / 1000)
    for rate in (min(vk, 900), int(min(vk, 900) * .85), int(min(vk, 900) * .7)):
        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
             "-preset", "medium", "-crf", "26", "-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", "-ac", "2", "-shortest", "-movflags", "+faststart", final])
        mb = os.path.getsize(final) / 1e6; print("size MB", round(mb, 1), "maxrate", rate, flush=True)
        if mb <= MAX_MB:
            break
    print("done", final, round(total, 1), flush=True)


if __name__ == "__main__":
    a = sys.argv
    path = a[1]
    spec = parse_shots(path)
    mode = "thumb" if "--thumb" in a else "check" if "--check" in a else "full"
    build(spec, mode)
