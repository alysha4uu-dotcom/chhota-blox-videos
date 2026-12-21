"""Automatic Hindi Roblox-style obby Short: script -> voice -> animated blocky scenes -> captions -> mp4.
Everything is original (own blocky character and course), rendered with PIL, voice from offline espeak-ng.
"""
import math, random, subprocess, wave, os, sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import tts_hi

W, H, FPS = 720, 1280, 30
GY, LY = 820, 935                 # ground (platform top) and lava surface, in screen y
FONT_B = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
OUT = os.environ.get("SHORT_OUT", "/home/claude/shortmaker/out")
os.makedirs(OUT, exist_ok=True)

DEFAULT_THEME = dict(
    sky_top=(92, 170, 255), sky_bot=(200, 235, 255),
    hill1=(120, 190, 150), hill2=(90, 165, 120),
    haz_base=(225, 70, 12), haz_mid=(255, 130, 25), haz_hi=(255, 175, 50), haz_bub=(255, 215, 90),
    splash=[(255, 140, 30), (255, 200, 60), (255, 90, 20)],
    dirt=(122, 86, 58), dirt_d=(98, 68, 46), grass=(84, 186, 92), stud=(110, 205, 118),
    skin=(253, 206, 40), shirt=(255, 128, 20), pants=(46, 160, 96),
)
T = dict(DEFAULT_THEME)

SCRIPT = {
    "channel": "छोटा ब्लॉक्स गेमर",
    "title": "लावा ओबी चैलेंज",
    "lines": [
        "दोस्तों, ये लावा ओबी एक ही बार में पार करना नामुमकिन है!",
        "तो चलो देखते हैं, मैं कर पाता हूँ या नहीं?",
        "पहली छलांग आसान थी... दूसरी... अरे नहीं!",
        "गिर गया लावा में! लेकिन मैं हार नहीं मानूँगा।",
        "इस बार पक्का! एक... दो... और पार हो गया!",
        "मज़ा आया तो लाइक और सब्सक्राइब ज़रूर करना!",
    ],
}

# ---------------------------------------------------------------- course
PLATFORMS = [(-400, 500), (760, 1300), (1600, 2000), (2260, 3100)]
CHECKPOINT_X = 900
GATE = (2650, 2790)
A_APEX = 170
SPEED_AIR = 1.25
S_END = (1 + math.sqrt(1 + (LY - GY) / A_APEX)) / 2   # parabola parameter where a failed jump hits lava


class Run:
    """A scripted run: ground legs and jump legs, timed so the whole thing lasts exactly `total` seconds."""
    def __init__(self, start_x, plan, total):
        self.start_x, self.plan = start_x, plan
        d_eff, x = 0.0, start_x
        for leg in plan:
            if leg[0] == "g":
                d_eff += leg[1] - x; x = leg[1]
            else:
                d_eff += leg[1] * leg[2] / SPEED_AIR; x += leg[1]
        self.v = d_eff / total
        self.legs, t, x = [], 0.0, start_x
        for leg in plan:
            if leg[0] == "g":
                dur = (leg[1] - x) / self.v
                self.legs.append(dict(k="g", t0=t, dur=dur, x0=x, x1=leg[1])); x = leg[1]
            else:
                L, S = leg[1], leg[2]
                dur = L * S / (SPEED_AIR * self.v)
                self.legs.append(dict(k="j", t0=t, dur=dur, x0=x, L=L, S=S)); x += L
            t += dur
        self.total = t

    def at(self, t):
        t = max(0.0, min(t, self.total))
        for leg in self.legs:
            if t <= leg["t0"] + leg["dur"] + 1e-9:
                u = (t - leg["t0"]) / leg["dur"] if leg["dur"] > 0 else 1
                if leg["k"] == "g":
                    return leg["x0"] + (leg["x1"] - leg["x0"]) * u, 0.0, "run"
                s = u * leg["S"]
                h = 4 * A_APEX * s * (1 - s)
                return leg["x0"] + leg["L"] * s, h, ("fall" if s > 1 else "jump")
        leg = self.legs[-1]
        return leg["x0"], 0.0, "run"

    def events(self, t_off):
        ev = []
        for leg in self.legs:
            if leg["k"] == "j":
                ev.append(("jump", t_off + leg["t0"]))
                ev.append(("splash" if leg["S"] > 1 else "land", t_off + leg["t0"] + leg["dur"]))
        return ev

    def time_at_x(self, X):
        for leg in self.legs:
            if leg["k"] == "g" and leg["x0"] <= X <= leg["x1"]:
                return leg["t0"] + (X - leg["x0"]) / self.v
        return None


# ---------------------------------------------------------------- text
def text_img(txt, size, fill=(255, 255, 255), stroke=(0, 0, 0), sw=7, maxw=640, gap=1.25):
    font = ImageFont.truetype(FONT_B, size, layout_engine=ImageFont.Layout.RAQM)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    lines, cur = [], ""
    for w in txt.split(" "):
        t = (cur + " " + w).strip()
        if tmp.textlength(t, font=font) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    lines.append(cur)
    lh = int(size * gap)
    wd = int(max(tmp.textlength(l, font=font) for l in lines)) + 2 * sw + 16
    ht = lh * len(lines) + 2 * sw + int(size * 0.5)
    im = Image.new("RGBA", (wd, ht), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        lw = tmp.textlength(l, font=font)
        d.text(((wd - lw) / 2, sw + int(size * 0.3) + i * lh), l, font=font, fill=fill,
               stroke_width=sw, stroke_fill=stroke)
    return im


def paste_c(base, im, cx, cy):
    base.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)


# ---------------------------------------------------------------- audio
SR = 44100

def tone(freq, dur, kind="sine", amp=1.0):
    t = np.arange(int(SR * dur)) / SR
    ph = 2 * np.pi * (freq * t if np.isscalar(freq) else np.cumsum(freq) / SR)
    if kind == "sine": w = np.sin(ph)
    elif kind == "square": w = np.sign(np.sin(ph)) * 0.6
    elif kind == "tri": w = 2 / np.pi * np.arcsin(np.sin(ph))
    else: w = np.sin(ph)
    return w * amp

def env(n, a=0.005, r=0.1):
    e = np.ones(n); na, nr = int(a * SR), int(r * SR)
    if na: e[:na] = np.linspace(0, 1, na)
    if nr: e[-nr:] *= np.linspace(1, 0, nr)
    return e

def sfx_boing():
    n = int(0.35 * SR); f = np.linspace(280, 760, n)
    return tone(f, 0.35) * env(n, 0.003, 0.2) * 0.5

def sfx_thud():
    n = int(0.14 * SR); f = np.linspace(150, 55, n)
    return tone(f, 0.14) * env(n, 0.002, 0.1) * 0.6

def sfx_splash():
    rng = np.random.default_rng(3); n = int(0.7 * SR)
    noise = rng.standard_normal(n)
    lp = np.convolve(noise, np.ones(18) / 18, mode="same")
    return lp * np.exp(-np.linspace(0, 6, n)) * 1.6 + tone(np.linspace(220, 70, n), 0.7) * np.exp(-np.linspace(0, 5, n)) * 0.4

def sfx_ding():
    return np.concatenate([tone(880, 0.12, "sine") * env(int(.12 * SR), .003, .08),
                           tone(1320, 0.28, "sine") * env(int(.28 * SR), .003, .22)]) * 0.45

def sfx_win():
    notes = [523.25, 659.25, 783.99, 1046.5, 783.99, 1046.5]
    parts = [tone(f, 0.14 if i < 5 else 0.5, "square") * env(int((0.14 if i < 5 else 0.5) * SR), .004, .08) * 0.25
             for i, f in enumerate(notes)]
    return np.concatenate(parts)

def bgm(total):
    bpm = 118; beat = 60 / bpm
    lead_notes = [523.25, 587.33, 659.25, 783.99, 659.25, 587.33, 523.25, 392.0]
    bass_notes = [130.81, 130.81, 98.0, 98.0, 110.0, 110.0, 87.31, 98.0]
    out = np.zeros(int(total * SR) + SR)
    i, t = 0, 0.0
    while t < total:
        for notes, kind, amp, dur in ((lead_notes, "square", 0.05, beat * 0.5), (bass_notes, "tri", 0.10, beat * 0.9)):
            f = notes[i % len(notes)]
            w = tone(f, dur, kind) * env(int(dur * SR), .004, .06) * amp
            s = int(t * SR); out[s:s + len(w)] += w[: len(out) - s]
        t += beat * (0.5 if False else 1.0); i += 1
    return out[: int(total * SR)]

def to44(path):
    with wave.open(path) as w:
        sr, n = w.getframerate(), w.getnframes()
        x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64) / 32768
    t_new = np.arange(int(len(x) * SR / sr)) / SR
    return np.interp(t_new, np.arange(len(x)) / sr, x)


# ---------------------------------------------------------------- drawing helpers
def rot_rect(d, px, py, w, h, ang, fill, outline=(30, 30, 40)):
    c, s = math.cos(ang), math.sin(ang)
    pts = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
    P = [(px + x * c + y * s, py - x * s + y * c) for x, y in pts]
    d.polygon(P, fill=fill, outline=outline)
    d.line(P + [P[0]], fill=outline, width=3)


def make_sky():
    im = Image.new("RGB", (W, H)); d = ImageDraw.Draw(im)
    top, bot = T["sky_top"], T["sky_bot"]
    for y in range(H):
        u = min(1, y / 900)
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * u) for i in range(3)))
    return im


def draw_clouds(d, cam):
    rnd = random.Random(7)
    for i in range(10):
        wx = i * 520 + rnd.randint(0, 200); y = 170 + rnd.randint(0, 330)
        sx = (wx - cam * 0.2) % (W + 700) - 250
        for dx, dy, r in ((0, 0, 42), (46, -14, 52), (100, 0, 40), (50, 14, 44)):
            d.ellipse([sx + dx - r, y + dy - r * .6, sx + dx + r, y + dy + r * .6], fill=(255, 255, 255))


def draw_hills(d, cam):
    for layer, (par, col, base, amp) in enumerate([(0.35, T["hill1"], 760, 90), (0.6, T["hill2"], 790, 60)]):
        pts = [(0, GY + 20)]
        for sx in range(0, W + 40, 40):
            wx = sx + cam * par
            pts.append((sx, base - amp * (0.5 + 0.5 * math.sin(wx / 170 + layer * 2)) - 20 * math.sin(wx / 63)))
        pts.append((W, GY + 20))
        d.polygon(pts, fill=col)


def draw_lava(d, cam, t):
    d.rectangle([0, LY, W, H], fill=T["haz_base"])
    pts = [(0, H)]
    for sx in range(0, W + 30, 30):
        pts.append((sx, LY - 6 + 9 * math.sin((sx + cam) / 55 + t * 3.2)))
    pts.append((W, H))
    d.polygon(pts, fill=T["haz_mid"])
    for sx in range(0, W + 30, 30):
        y = LY + 22 + 7 * math.sin((sx + cam) / 40 - t * 2.4)
        d.ellipse([sx - 18, y - 6, sx + 18, y + 6], fill=T["haz_hi"])
    rnd = random.Random(11)
    for i in range(14):
        bx = (rnd.randint(0, 3000) - cam * 1.0) % (W + 60) - 30
        ph = (t * 0.7 + rnd.random() * 5) % 1.0
        d.ellipse([bx - 7 * (1 - ph) - 3, LY + 80 - ph * 90, bx + 7 * (1 - ph) + 3, LY + 86 - ph * 90],
                  outline=T["haz_bub"], width=3)


def draw_platforms(d, cam):
    for x0, x1 in PLATFORMS:
        sx0, sx1 = x0 - cam, x1 - cam
        if sx1 < -4 or sx0 > W + 4: continue
        a, b = max(sx0, -5), min(sx1, W + 5)
        d.rectangle([a, GY, b, GY + 118], fill=T["dirt"], outline=(60, 40, 28), width=3)
        for k in range(int(x0 // 60), int(x1 // 60) + 1):      # dirt block lines
            lx = k * 60 - cam
            if a <= lx <= b: d.line([(lx, GY + 20), (lx, GY + 118)], fill=T["dirt_d"], width=3)
        d.line([(a, GY + 68), (b, GY + 68)], fill=T["dirt_d"], width=3)
        d.rectangle([a, GY, b, GY + 22], fill=T["grass"], outline=(40, 110, 50), width=3)
        for k in range(int(x0 // 40), int(x1 // 40) + 1):      # studs
            sx = k * 40 - cam + 20
            if a + 4 <= sx <= b - 4:
                d.rounded_rectangle([sx - 12, GY - 8, sx + 12, GY + 2], radius=3, fill=T["stud"], outline=(40, 110, 50), width=2)


def draw_checkpoint(d, cam, active):
    sx = CHECKPOINT_X - cam
    if -40 < sx < W + 40:
        d.rectangle([sx - 4, GY - 130, sx + 4, GY], fill=(235, 235, 235), outline=(60, 60, 60))
        col = (60, 220, 90) if active else (160, 160, 160)
        d.polygon([(sx + 4, GY - 130), (sx + 66, GY - 108), (sx + 4, GY - 86)], fill=col, outline=(40, 40, 40))


def draw_gate(d, cam):
    for gx in GATE:
        sx = gx - cam
        if -80 < sx < W + 80: d.rectangle([sx - 8, GY - 240, sx + 8, GY], fill=(245, 245, 245), outline=(40, 40, 40), width=3)
    sa, sb = GATE[0] - cam, GATE[1] - cam
    if sb > -20 and sa < W + 20:
        top, bot = GY - 270, GY - 215
        d.rectangle([sa - 8, top, sb + 8, bot], fill=(255, 255, 255), outline=(40, 40, 40), width=3)
        n = int((sb - sa + 16) // 18)
        for i in range(n):
            for j in range(3):
                if (i + j) % 2 == 0:
                    d.rectangle([sa - 8 + i * 18, top + j * 18, sa - 8 + (i + 1) * 18, top + (j + 1) * 18], fill=(30, 30, 30))


def draw_char(base, sx, foot_y, state, t, x_world, tag):
    d = ImageDraw.Draw(base)
    swing = math.sin(x_world / 22.0) * 0.85
    la = ra = ll = rl = 0.0
    bob = 0
    if state == "run":
        la, ra, ll, rl = -swing, swing, swing, -swing
    elif state == "jump":
        la, ra, ll, rl = -2.6, 2.6, 0.7, -0.5
    elif state == "fall":
        f = 0.5 * math.sin(t * 28)
        la, ra, ll, rl = -2.7 + f, 2.7 - f, 0.5 * math.sin(t * 26), -0.5 * math.sin(t * 26)
    elif state == "idle":
        bob = 2 * math.sin(t * 4)
        la, ra = -0.06, 0.06
    elif state == "win":
        bob = -14 * abs(math.sin(t * 6))
        la, ra = -2.8, 2.8
    fy = foot_y + bob
    hip, sh = fy - 52, fy - 112
    YEL, ORG, GRN = T["skin"], T["shirt"], T["pants"]
    rot_rect(d, sx - 14, hip, 24, 52, rl, GRN)
    rot_rect(d, sx + 14, hip, 24, 52, ll, GRN)
    d.rectangle([sx - 28, sh, sx + 28, hip + 2], fill=ORG, outline=(30, 30, 40), width=3)
    d.rectangle([sx - 28, sh + 22, sx + 28, sh + 32], fill=(255, 245, 230))
    rot_rect(d, sx - 38, sh + 6, 17, 54, la, YEL)
    rot_rect(d, sx + 38, sh + 6, 17, 54, ra, YEL)
    d.rectangle([sx - 23, sh - 46, sx + 23, sh - 2], fill=YEL, outline=(30, 30, 40), width=3)
    d.ellipse([sx - 12, sh - 31, sx - 5, sh - 20], fill=(30, 30, 40))
    d.ellipse([sx + 5, sh - 31, sx + 12, sh - 20], fill=(30, 30, 40))
    d.arc([sx - 12, sh - 28, sx + 12, sh - 10], 20, 160, fill=(30, 30, 40), width=3)
    paste_c(base, tag, sx, sh - 76)


def splash_particles(d, cx, t_since, seed=5):
    if t_since < 0 or t_since > 1.2: return
    rnd = random.Random(seed)
    for _ in range(18):
        vx, vy = rnd.uniform(-170, 170), rnd.uniform(240, 520)
        x = cx + vx * t_since; y = LY - (vy * t_since - 0.5 * 900 * t_since ** 2)
        if y < LY + 10:
            r = rnd.uniform(5, 11) * (1 - t_since / 1.4)
            d.ellipse([x - r, y - r, x + r, y + r], fill=rnd.choice(T["splash"]))


def confetti(d, t_since):
    if t_since < 0: return
    rnd = random.Random(21)
    for i in range(70):
        x0 = rnd.uniform(0, W); vy = rnd.uniform(120, 300); sway = rnd.uniform(0, 6.28)
        y = -30 + vy * t_since * 1.1 + (rnd.random() * 200 if t_since < 0.01 else 0)
        y = (y + i * 13) % (H + 60) - 30 if t_since > 2.0 else y
        x = x0 + 28 * math.sin(t_since * 4 + sway)
        if 0 <= y <= H:
            c = rnd.choice([(255, 80, 80), (255, 220, 60), (90, 200, 255), (130, 255, 130), (255, 130, 220)])
            d.rectangle([x, y, x + 12, y + 8], fill=c)


def ease(u):
    u = max(0, min(1, u)); return u * u * (3 - 2 * u)


# ---------------------------------------------------------------- build
def main(tag_name="short_01", spec=None):
    global SCRIPT
    if spec:
        SCRIPT = {**SCRIPT, **{k: spec[k] for k in ("channel", "title", "lines") if k in spec}}
        T.update({k: (tuple(v) if k != "splash" else [tuple(c) for c in v]) for k, v in spec.get("theme", {}).items()})
    lines = SCRIPT["lines"]
    assert len(lines) == 6, "need exactly 6 narration lines"
    os.makedirs("/tmp/short_work", exist_ok=True)
    durs = []
    for i, ln in enumerate(lines):
        durs.append(tts_hi.speak(ln, f"/tmp/short_work/l{i}.wav", speed=148, pitch=72))
    d1, d2, d3, d4, d5, d6 = durs

    # timeline (seconds)
    s1 = 0.5;            e1 = s1 + d1
    s2 = e1 + 0.3;       e2 = s2 + d2
    tR1 = e2 + 0.95                       # attempt 1 starts with line 3
    s3 = tR1;            e3 = s3 + d3
    T1 = d3 + 0.1                         # lava hit just after "...अरे नहीं!"
    s4 = e3 + 0.45;      e4 = s4 + d4
    t_resp = min(s4 + 1.7, e4 - 0.5)      # respawn at checkpoint
    s5 = e4 + 0.45;      e5 = s5 + d5
    T2 = d5 - 0.05
    s6 = e5 + 0.9;       e6 = s6 + d6
    total = e6 + 1.1
    starts = [s1, s2, s3, s4, s5, s6]

    run1 = Run(120, [("g", 430), ("j", 400, 1.0), ("g", 1290), ("j", 220, S_END)], T1)
    run2 = Run(CHECKPOINT_X, [("g", 1230), ("j", 400, 1.0), ("g", 1930), ("j", 400, 1.0), ("g", 2720)], T2)
    print(f"durations {['%.2f' % x for x in durs]} total {total:.1f}s  v1={run1.v:.0f} v2={run2.v:.0f}")

    # ---- audio
    n = int(total * SR) + SR
    voice = np.zeros(n)
    for i, st in enumerate(starts):
        v = to44(f"/tmp/short_work/l{i}.wav"); a = int(st * SR); voice[a:a + len(v)] += v[: n - a]
    voice *= 0.85 / max(1e-6, np.abs(voice).max())
    fx = np.zeros(n)
    def put(arr, t, g=1.0):
        a = int(t * SR); fx[a:a + len(arr)] += arr[: n - a] * g
    ev = run1.events(tR1) + run2.events(s5)
    for kind, t in ev:
        put({"jump": sfx_boing(), "land": sfx_thud(), "splash": sfx_splash()}[kind], t)
    t_splash = [t for k, t in ev if k == "splash"][0]
    put(sfx_ding(), t_resp)
    t_win = s5 + run2.total
    put(sfx_win(), t_win)
    mix = voice + fx[:n] + np.pad(bgm(total), (0, n - int(total * SR)))[:n] * 0.9
    mix = np.clip(mix / max(1.0, np.abs(mix).max()) * 0.95, -1, 1)
    wav_path = "/tmp/short_work/mix.wav"
    with wave.open(wav_path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        st = (mix[: int(total * SR)] * 32767).astype(np.int16)
        w.writeframes(np.column_stack([st, st]).tobytes())

    # ---- captions (3-word chunks timed by length)
    chunks = []
    for i, ln in enumerate(lines):
        words = ln.replace("...", "…").split(" ")
        groups = [" ".join(words[k:k + 3]) for k in range(0, len(words), 3)]
        wts = [len(g) for g in groups]; tot = sum(wts); t = starts[i]
        for gi, g in enumerate(groups):
            dd = durs[i] * wts[gi] / tot
            col = (255, 255, 255) if gi % 2 == 0 else (255, 230, 70)
            chunks.append((t, t + dd + (0.15 if gi == len(groups) - 1 else 0), text_img(g, 76, col, sw=8)))
            t += dd

    title = text_img(SCRIPT["title"], 58, (255, 235, 60), sw=8)
    try1 = text_img("TRY #1", 40, (255, 255, 255), sw=6)
    try2 = text_img("TRY #2", 40, (120, 255, 150), sw=6)
    chan = text_img(SCRIPT["channel"], 64, (255, 255, 255), sw=8)
    tag = Image.new("RGBA", (190, 34), (0, 0, 0, 0))
    ImageDraw.Draw(tag).rounded_rectangle([0, 0, 189, 33], radius=10, fill=(20, 20, 30, 190))
    tt = text_img(SCRIPT["channel"], 20, (255, 255, 255), sw=0, maxw=300)
    tag.paste(tt, ((190 - tt.width) // 2, (34 - tt.height) // 2 - 1), tt)
    sub_font = ImageFont.truetype(FONT_B, 40)
    sky = make_sky()

    # checkpoint time (first pass in attempt 1)
    t_cp = tR1 + run1.time_at_x(CHECKPOINT_X)

    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", wav_path, "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", f"{OUT}/{tag_name}.mp4"],
        stdin=subprocess.PIPE)

    cam, last_px, frames = 0.0, 120.0, int(total * FPS)
    still_times = [1.0, s3 + 1.2, t_splash + 0.25, t_resp + 0.6, e5 - 0.1, s6 + 1.2]
    stills = {int(x * FPS): f"{OUT}/{tag_name}_f{i}.png" for i, x in enumerate(still_times)}
    for fi in range(frames):
        t = fi / FPS
        # ---- player state
        vis, state, px, ph = True, "idle", 120.0, 0.0
        if t < tR1:
            px, state = 120.0, "idle"
        elif t < tR1 + run1.total:
            px, ph, state = run1.at(t - tR1)
            if tR1 + run1.total - t < 0.02: vis = False
        elif t < t_resp:
            vis = False; px = last_px
        elif t < s5:
            px, state = CHECKPOINT_X, "idle"
        elif t < s5 + run2.total:
            px, ph, state = run2.at(t - s5)
        else:
            px, ph, state = run2.at(run2.total)[0], 0.0, "win"
        if state in ("run", "jump", "fall") or (t >= t_resp):
            last_px = px if vis else last_px
        if tR1 <= t < tR1 + run1.total:
            last_px = px
        # hide when the character has sunk into lava
        if GY - ph > LY - 4 and state == "fall": vis = False

        # ---- camera
        if s2 <= t < tR1:
            u = (t - s2) / (e2 - s2 - 0.1)
            back = (t - e2) / 0.85
            target = 2250 * ease(u) if t < e2 else 2250 * (1 - ease(back))
        else:
            target = min(max(px - 230, 0), 3000 - W + 80)
            if t_splash <= t < t_resp: target = min(max(last_px - 230, 0), 3000)
        cam += (target - cam) * (0.5 if s2 <= t < tR1 else 0.14)

        # ---- draw
        base = sky.copy(); d = ImageDraw.Draw(base)
        draw_clouds(d, cam); draw_hills(d, cam); draw_lava(d, cam, t)
        draw_platforms(d, cam); draw_checkpoint(d, cam, t >= t_cp); draw_gate(d, cam)
        if vis:
            draw_char(base, px - cam, GY - ph, state, t, px, tag)
        d = ImageDraw.Draw(base)
        splash_particles(d, last_px - cam, t - t_splash)
        if t >= t_win: confetti(d, t - t_win)
        # flash on respawn
        if 0 <= t - t_resp < 0.45:
            base = Image.blend(base, Image.new("RGB", (W, H), (255, 255, 255)), 0.8 * (1 - (t - t_resp) / 0.45))
        # ui
        paste_c(base, title, W / 2, 105)
        if t >= tR1:
            paste_c(base, try2 if t >= t_resp else try1, W / 2, 190)
        for a, b, im in chunks:
            if a <= t < b: paste_c(base, im, W / 2, 1090)
        if t >= s6:
            u = t - s6
            sc = 1 + 0.06 * math.sin(u * 6)
            bw, bh = int(560 * sc), int(120 * sc)
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
            od.rounded_rectangle([W / 2 - bw / 2, 440 - bh / 2, W / 2 + bw / 2, 440 + bh / 2], radius=30, fill=(230, 30, 30, 235), outline=(255, 255, 255, 255), width=5)
            base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
            paste_c(base, chan, W / 2, 440)
        if fi in stills: base.save(stills[fi])
        ff.stdin.write(base.tobytes())
    ff.stdin.close(); ff.wait()
    json.dump({"total": total, "durs": durs, "starts": starts}, open(f"{OUT}/{tag_name}.json", "w"))
    print("done", f"{OUT}/{tag_name}.mp4", f"{total:.1f}s")


if __name__ == "__main__":
    # usage: python make_short.py [spec.json]   (spec: {"id","title","channel","lines":[6 Hindi lines],"theme":{...}})
    if len(sys.argv) > 1:
        sp = json.load(open(sys.argv[1], encoding="utf-8"))
        main(sp.get("id", "short"), sp)
    else:
        main()
