"""Hindi mythology story video (16:9, ~5 min): narration + drawn silhouette scenes + captions + drone music.
Spec JSON: {"id","title","scenes":[{"text": "...", "sky": "dawn", "els": [["sun", {...}], ...]}, ...]}
Everything is drawn in code (no copyrighted art). Deities are shown only as faceless silhouettes or symbols.
"""
import json, math, os, random, subprocess, sys, wave, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import tts_hi

W, H, FPS = 1280, 720, 20
XF = 0.6                 # crossfade seconds
GROUND = 600
FONT = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
SR = 44100
OUT = os.environ.get("STORY_OUT", "/home/claude/out")

SKY = {
    "dawn": ((45, 35, 100), (255, 150, 95)), "sunrise": ((70, 95, 185), (255, 190, 115)),
    "day": ((70, 150, 235), (205, 236, 255)), "bright": ((50, 130, 230), (170, 220, 255)),
    "dusk": ((55, 40, 100), (255, 125, 85)), "night": ((8, 10, 38), (45, 45, 105)),
    "golden": ((255, 190, 90), (255, 240, 200)), "gray": ((70, 72, 82), (135, 135, 145)),
    "storm": ((35, 35, 60), (110, 100, 130)), "heaven": ((90, 90, 190), (250, 215, 170)),
    "deep": ((15, 20, 55), (70, 60, 120)), "blue": ((30, 90, 190), (150, 205, 250)),
}


# ------------------------------------------------------------ helpers
@functools.lru_cache(maxsize=None)
def sky_img(name):
    top, bot = SKY[name]
    t = np.linspace(0, 1, H)[:, None, None]
    arr = np.array(top)[None, None, :] * (1 - t) + np.array(bot)[None, None, :] * t
    arr = np.repeat(arr, W, axis=1).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


@functools.lru_cache(maxsize=None)
def glow(r, color, strength):
    n = 2 * r
    y, x = np.mgrid[0:n, 0:n]
    d = np.sqrt((x - r) ** 2 + (y - r) ** 2) / r
    a = np.clip(1 - d, 0, 1) ** 2 * strength * 255
    arr = np.zeros((n, n, 4), dtype=np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = color
    arr[..., 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def paste_glow(img, cx, cy, r, color, strength=1.0):
    g = glow(int(r), tuple(color), strength)
    img.paste(g, (int(cx - r), int(cy - r)), g)


def text_img(txt, size, fill=(255, 255, 255), stroke=(0, 0, 0), sw=6, maxw=1100, gap=1.3):
    font = ImageFont.truetype(FONT, size, layout_engine=ImageFont.Layout.RAQM)
    tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    lines, cur = [], ""
    for w in txt.split(" "):
        t = (cur + " " + w).strip()
        if tmp.textlength(t, font=font) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    lines.append(cur)
    lh = int(size * gap)
    wd = int(max(tmp.textlength(l, font=font) for l in lines)) + 2 * sw + 16
    ht = lh * len(lines) + 2 * sw + int(size * 0.5)
    im = Image.new("RGBA", (wd, ht), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        lw = tmp.textlength(l, font=font)
        d.text(((wd - lw) / 2, sw + int(size * 0.3) + i * lh), l, font=font, fill=fill, stroke_width=sw, stroke_fill=stroke)
    return im


def paste_c(base, im, cx, cy):
    base.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)


# ------------------------------------------------------------ sprites
def _sprite(w, h):
    s = Image.new("RGBA", (w, h), (0, 0, 0, 0)); return s, ImageDraw.Draw(s)


@functools.lru_cache(maxsize=None)
def monkey_sprite(pose, color):
    s, d = _sprite(260, 260); c = tuple(color) + (255,)
    def tail(pts, wd=9):
        d.line(pts, fill=c, width=wd, joint="curve")
        for p in pts: d.ellipse([p[0] - wd / 2, p[1] - wd / 2, p[0] + wd / 2, p[1] + wd / 2], fill=c)
    if pose == "sit":
        d.ellipse([90, 110, 150, 195], fill=c); d.ellipse([104, 62, 152, 110], fill=c)
        d.ellipse([92, 72, 108, 90], fill=c); d.ellipse([148, 72, 164, 90], fill=c); d.ellipse([140, 88, 160, 104], fill=c)
        d.line([(118, 125), (150, 152)], fill=c, width=11); d.line([(100, 130), (94, 170)], fill=c, width=11)
        d.ellipse([86, 182, 128, 204], fill=c); d.ellipse([118, 182, 162, 204], fill=c)
        tail([(96, 178), (60, 172), (40, 140), (46, 100), (62, 78)])
    elif pose == "stand":
        d.ellipse([100, 90, 152, 172], fill=c); d.ellipse([104, 48, 152, 96], fill=c)
        d.ellipse([92, 58, 108, 76], fill=c); d.ellipse([148, 58, 164, 76], fill=c); d.ellipse([142, 72, 162, 90], fill=c)
        d.line([(116, 165), (110, 222)], fill=c, width=12); d.line([(138, 165), (148, 222)], fill=c, width=12)
        d.line([(110, 112), (84, 84)], fill=c, width=11); d.line([(146, 112), (172, 84)], fill=c, width=11)
        tail([(104, 160), (70, 160), (52, 130), (58, 92), (76, 70)])
    elif pose in ("leap", "fall"):
        d.ellipse([70, 108, 172, 152], fill=c); d.ellipse([160, 96, 206, 142], fill=c)
        d.ellipse([160, 88, 176, 106], fill=c); d.ellipse([186, 88, 202, 106], fill=c); d.ellipse([196, 112, 214, 130], fill=c)
        d.line([(160, 122), (218, 100)], fill=c, width=10); d.line([(150, 128), (212, 130)], fill=c, width=10)
        d.line([(82, 136), (30, 152)], fill=c, width=11); d.line([(96, 142), (44, 176)], fill=c, width=11)
        tail([(72, 124), (46, 112), (30, 90), (12, 84)], 8)
    elif pose == "lie":
        d.ellipse([60, 150, 172, 196], fill=c); d.ellipse([164, 146, 208, 190], fill=c)
        d.ellipse([164, 138, 178, 154], fill=c); d.ellipse([190, 138, 204, 154], fill=c); d.ellipse([198, 162, 214, 178], fill=c)
        d.line([(80, 190), (58, 206)], fill=c, width=10); d.line([(120, 190), (110, 208)], fill=c, width=10)
        tail([(62, 176), (34, 170), (18, 150), (20, 130)], 8)
    return s


@functools.lru_cache(maxsize=None)
def person_sprite(kind, pose, color):
    s, d = _sprite(200, 320); c = tuple(color) + (255,)
    d.ellipse([80, 25, 120, 65], fill=c)
    if kind == "woman":
        d.ellipse([88, 8, 112, 30], fill=c)
        d.polygon([(80, 70), (120, 70), (118, 118), (150, 300), (50, 300), (82, 118)], fill=c)
    else:
        d.polygon([(78, 70), (122, 70), (118, 170), (82, 170)], fill=c)
        d.polygon([(82, 165), (118, 165), (124, 300), (104, 300), (100, 210), (96, 300), (76, 300)], fill=c)
    if kind == "indra":
        d.polygon([(80, 32), (86, 6), (93, 26), (100, -2), (107, 26), (114, 6), (120, 32)], fill=(255, 205, 70, 255))
    if pose == "pray":
        d.line([(78, 76), (92, 118)], fill=c, width=11); d.line([(122, 76), (108, 118)], fill=c, width=11)
        d.ellipse([92, 108, 108, 126], fill=c)
    else:
        d.line([(78, 76), (66, 150)], fill=c, width=11); d.line([(122, 76), (134, 150)], fill=c, width=11)
    return s


@functools.lru_cache(maxsize=None)
def elephant_sprite(color):
    s, d = _sprite(520, 360); c = tuple(color) + (255,)
    d.ellipse([100, 100, 400, 262], fill=c); d.ellipse([356, 90, 482, 222], fill=c); d.ellipse([346, 108, 424, 214], fill=c)
    d.line([(470, 172), (490, 232), (482, 290), (455, 312)], fill=c, width=28, joint="curve")
    d.line([(455, 202), (495, 216), (506, 242)], fill=(240, 235, 220, 255), width=8)
    for x in (132, 200, 300, 362): d.rectangle([x, 240, x + 40, 342], fill=c)
    d.line([(100, 150), (70, 200), (76, 252)], fill=c, width=9)
    d.polygon([(190, 102), (310, 102), (322, 152), (178, 152)], fill=(222, 172, 60, 255))
    return s


@functools.lru_cache(maxsize=None)
def temple_sprite(color):
    s, d = _sprite(300, 400); c = tuple(color) + (255,)
    for r in ([40, 330, 260, 382], [60, 270, 240, 332], [85, 215, 215, 272], [105, 165, 195, 217], [125, 125, 175, 167]):
        d.rectangle(r, fill=c)
    d.ellipse([133, 80, 167, 130], fill=c); d.ellipse([142, 66, 158, 84], fill=c)
    d.line([(150, 70), (150, 26)], fill=c, width=4); d.polygon([(150, 26), (190, 38), (150, 50)], fill=(255, 140, 40, 255))
    d.ellipse([130, 338, 170, 384], fill=(255, 205, 110, 255))
    return s


def tinted(sprite, s, flip=False, angle=0):
    im = sprite
    if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if abs(s - 1) > 0.01: im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    if angle: im = im.rotate(angle, expand=True, resample=Image.BICUBIC)
    return im


# ------------------------------------------------------------ elements
def el_sun(img, d, t, u, p, D):
    x, y = p["x"], p["y"] + (p.get("y1", p["y"]) - p["y"]) * u
    r = p.get("r", 70); col = tuple(p.get("color", (255, 200, 80)))
    pulse = 1 + 0.04 * math.sin(t * 2.0)
    paste_glow(img, x, y, r * 3.4 * pulse, col, 0.75 * p.get("glow", 1))
    d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def el_stars(img, d, t, u, p, D):
    rnd = random.Random(5)
    for i in range(p.get("n", 80)):
        x, y = rnd.randint(0, W), rnd.randint(0, p.get("maxy", 400)); b = 150 + int(100 * math.sin(t * 2 + i))
        r = rnd.choice([1, 1, 2]); d.ellipse([x - r, y - r, x + r, y + r], fill=(b, b, min(255, b + 20)))


def el_clouds(img, d, t, u, p, D):
    rnd = random.Random(p.get("seed", 3)); col = tuple(p.get("color", (255, 255, 255)))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov); a = p.get("alpha", 210)
    for i in range(p.get("n", 5)):
        base = rnd.randint(0, W + 400); y = rnd.randint(p.get("y0", 60), p.get("y1", 300)); sc = rnd.uniform(0.8, 1.6)
        x = (base + p.get("speed", 12) * t + (p.get("dy", 0) * 0)) % (W + 500) - 250
        yy = y + p.get("fall", 0) * t
        for dx, dy, r in ((0, 0, 42), (50, -16, 54), (104, 0, 42), (52, 14, 46)):
            od.ellipse([x + dx * sc - r * sc, yy + dy * sc - r * .55 * sc, x + dx * sc + r * sc, yy + dy * sc + r * .55 * sc], fill=col + (a,))
    img.paste(ov, (0, 0), ov)


def el_mount(img, d, t, u, p, D):
    for col, base, amp, freq, ph in p["layers"]:
        pts = [(0, H)]
        for x in range(0, W + 40, 40):
            pts.append((x, base - amp * (0.5 + 0.5 * math.sin(x / freq + ph)) - 0.25 * amp * math.sin(x / (freq * 0.43) + ph)))
        pts.append((W, H)); d.polygon(pts, fill=tuple(col))


def el_ground(img, d, t, u, p, D):
    d.rectangle([0, p.get("y", GROUND), W, H], fill=tuple(p.get("color", (30, 60, 35))))


def el_forest(img, d, t, u, p, D):
    rnd = random.Random(p.get("seed", 9)); col = tuple(p.get("color", (20, 70, 40))); y = p.get("y", GROUND)
    for i in range(p.get("n", 22)):
        x = i * (W / p.get("n", 22)) + rnd.randint(-20, 20); h = p.get("h", 150) * rnd.uniform(0.7, 1.3)
        sw = 6 * math.sin(t * 1.5 + i) * p.get("sway", 1)
        d.rectangle([x - 5, y - h * 0.4, x + 5, y + 10], fill=tuple(int(c * 0.6) for c in col))
        for k, rr in enumerate((0.5, 0.38, 0.27)):
            cx = x + sw * (k + 1) * 0.5; cy = y - h * (0.5 + 0.25 * k)
            d.ellipse([cx - h * rr, cy - h * 0.3, cx + h * rr, cy + h * 0.3], fill=col)


def el_birds(img, d, t, u, p, D):
    rnd = random.Random(p.get("seed", 4)); col = tuple(p.get("color", (30, 30, 45)))
    for i in range(p.get("n", 6)):
        x = (rnd.randint(0, W) + p.get("speed", 60) * t) % (W + 100) - 50; y = p.get("y", 200) + rnd.randint(-60, 60) + 8 * math.sin(t * 2 + i)
        f = 8 * math.sin(t * 9 + i * 2)
        d.line([(x - 14, y - f), (x, y), (x + 14, y - f)], fill=col, width=3)


def el_hut(img, d, t, u, p, D):
    x, y, s = p["x"], p.get("y", GROUND), p.get("s", 1.0)
    d.rectangle([x - 55 * s, y - 70 * s, x + 55 * s, y], fill=(60, 40, 30))
    d.polygon([(x - 75 * s, y - 68 * s), (x, y - 135 * s), (x + 75 * s, y - 68 * s)], fill=(45, 30, 24))
    d.rectangle([x - 14 * s, y - 50 * s, x + 14 * s, y], fill=(255, 190, 90))


def el_person(img, d, t, u, p, D):
    sp = person_sprite(p.get("kind", "man"), p.get("pose", "stand"), tuple(p.get("color", (25, 18, 30))))
    s = p.get("s", 1.0); im = tinted(sp, s, p.get("flip", False))
    x = p["x"] + p.get("dx", 0) * t; y = p.get("y", GROUND) + 2 * math.sin(t * 2) * (0 if p.get("still") else 1)
    img.paste(im, (int(x - im.width / 2), int(y - im.height)), im)


def el_monkey(img, d, t, u, p, D):
    sp = monkey_sprite(p.get("pose", "sit"), tuple(p.get("color", (28, 20, 32))))
    pose2 = p.get("pose2");
    if pose2 and u > p.get("switch", 0.5): sp = monkey_sprite(pose2, tuple(p.get("color", (28, 20, 32))))
    ang = p.get("angle", 0) + p.get("dangle", 0) * t
    im = tinted(sp, p.get("s", 1.0), p.get("flip", False), ang)
    x = p["x"] + p.get("dx", 0) * t; y = p["y"] + p.get("dy", 0) * t
    bob = 4 * math.sin(t * 3) if p.get("bob", True) else 0
    img.paste(im, (int(x - im.width / 2), int(y - im.height + bob)), im)


def el_elephant(img, d, t, u, p, D):
    s = p.get("s", 1.0); im = tinted(elephant_sprite(tuple(p.get("color", (35, 28, 50)))), s, p.get("flip", False))
    x = p["x"] + p.get("dx", 0) * t; y = p["y"] + 5 * math.sin(t * 2)
    img.paste(im, (int(x - im.width / 2), int(y - im.height)), im)
    r = tinted(person_sprite("indra", "stand", (35, 28, 50)), 0.5 * s)
    img.paste(r, (int(x - r.width / 2 - 10 * s), int(y - im.height - r.height + 120 * s)), r)


def el_rays(img, d, t, u, p, D):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    n = p.get("n", 14); col = tuple(p.get("color", (255, 225, 130))); a = p.get("alpha", 60); L = p.get("len", 1200)
    for i in range(n):
        ang = (i / n) * 2 * math.pi + t * p.get("speed", 0.12); w = 0.07
        od.polygon([(p["x"], p["y"]), (p["x"] + L * math.cos(ang - w), p["y"] + L * math.sin(ang - w)),
                    (p["x"] + L * math.cos(ang + w), p["y"] + L * math.sin(ang + w))], fill=col + (a,))
    img.paste(ov, (0, 0), ov)


def el_wind(img, d, t, u, p, D):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov); rnd = random.Random(p.get("seed", 2))
    col = tuple(p.get("color", (225, 240, 255))); a = p.get("alpha", 110)
    for i in range(p.get("n", 7)):
        y0 = rnd.randint(p.get("y0", 120), p.get("y1", 520)); ph = rnd.random() * 6; L = rnd.randint(220, 420)
        x0 = (rnd.randint(0, W) + p.get("speed", 220) * t) % (W + L) - L
        pts = [(x0 + k * 14, y0 + 16 * math.sin(k * 0.45 + t * 3 + ph)) for k in range(L // 14)]
        od.line(pts, fill=col + (a,), width=4)
    img.paste(ov, (0, 0), ov)


def el_flash(img, d, t, u, p, D):
    dur = p.get("dur", 0.5)
    if t < dur:
        a = 1 - t / dur; img.paste(Image.new("RGB", (W, H), (255, 255, 255)), (0, 0), Image.new("L", (W, H), int(230 * a)))


def el_vajra(img, d, t, u, p, D):
    rnd = random.Random(int(t * 6) % 3 + 1); x1, y1, x2, y2 = p["x1"], p["y1"], p["x2"], p["y2"]
    pts = [(x1, y1)]
    for k in range(1, 6):
        f = k / 6; pts.append((x1 + (x2 - x1) * f + rnd.randint(-40, 40), y1 + (y2 - y1) * f))
    pts.append((x2, y2)); paste_glow(img, x2, y2, 130, (255, 240, 150), 0.8)
    d.line(pts, fill=(255, 235, 120), width=14); d.line(pts, fill=(255, 255, 255), width=5)


def el_eclipse(img, d, t, u, p, D):
    r = p.get("r", 70) + 3; x, y = p["x"], p["y"]; cover = p.get("c0", 0) + (p.get("c1", 1) - p.get("c0", 0)) * u
    cx = x - r * 2.2 * (1 - cover)
    d.ellipse([cx - r, y - r, cx + r, y + r], fill=(15, 10, 25))


def el_rahu(img, d, t, u, p, D):
    x = p["x"] + p.get("dx", 0) * t; y = p["y"] + 6 * math.sin(t * 3); r = p.get("r", 56)
    pts = [(x - r - k * 12, y + 14 * math.sin(k * 0.6 + t * 4)) for k in range(14)]
    d.line(pts, fill=(40, 20, 60), width=24)
    d.ellipse([x - r, y - r, x + r, y + r], fill=(30, 15, 48))
    for ex in (-18, 18): d.ellipse([x + ex - 7, y - 12, x + ex + 7, y + 2], fill=(255, 220, 90))


def el_lotus(img, d, t, u, p, D):
    x, y, s = p["x"], p["y"], p.get("s", 1.0)
    paste_glow(img, x, y - 40 * s, 260 * s, (255, 220, 130), 0.8)
    for ang in (-70, -45, -20, 0, 20, 45, 70):
        a = math.radians(ang - 90); L = 110 * s
        tipx, tipy = x + L * math.cos(a), y + L * math.sin(a) * 0.9
        px, py = -math.sin(a) * 26 * s, math.cos(a) * 26 * s
        d.polygon([(x, y), (x + (tipx - x) * 0.5 + px, y + (tipy - y) * 0.5 + py), (tipx, tipy), (x + (tipx - x) * 0.5 - px, y + (tipy - y) * 0.5 - py)],
                  fill=(255, 175, 205), outline=(255, 235, 245))
    d.ellipse([x - 70 * s, y - 6, x + 70 * s, y + 16 * s], fill=(255, 235, 170))


def el_cave(img, d, t, u, p, D):
    x, y, s = p["x"], p["y"], p.get("s", 1.0)
    d.pieslice([x - 140 * s, y - 220 * s, x + 140 * s, y + 60 * s], 180, 360, fill=(10, 8, 14)); d.rectangle([x - 140 * s, y - 80 * s, x + 140 * s, y], fill=(10, 8, 14))


def el_temple(img, d, t, u, p, D):
    im = tinted(temple_sprite(tuple(p.get("color", (30, 22, 40)))), p.get("s", 1.0))
    img.paste(im, (int(p["x"] - im.width / 2), int(p.get("y", GROUND) - im.height)), im)


def el_petals(img, d, t, u, p, D):
    rnd = random.Random(p.get("seed", 8)); cols = p.get("colors", [[255, 160, 190], [255, 220, 120], [255, 255, 255]])
    for i in range(p.get("n", 40)):
        x0 = rnd.randint(0, W); sp = rnd.uniform(40, 90); ph = rnd.random() * 6
        x = (x0 + 30 * math.sin(t * 1.5 + ph)) % W; y = (rnd.randint(0, H) + sp * t) % (H + 40) - 20
        c = tuple(cols[i % len(cols)]); d.ellipse([x - 5, y - 3, x + 5, y + 3], fill=c)


def el_diya(img, d, t, u, p, D):
    x, y = p["x"], p["y"]; fl = 1 + 0.15 * math.sin(t * 9 + x)
    paste_glow(img, x, y - 18, 90, (255, 190, 80), 0.7 * fl)
    d.pieslice([x - 24, y - 12, x + 24, y + 20], 0, 180, fill=(140, 70, 30)); d.ellipse([x - 7, y - 36 * fl, x + 7, y - 8], fill=(255, 215, 90))


def el_heaven(img, d, t, u, p, D):
    for x in range(80, W, 220):
        d.rectangle([x, 150, x + 36, 560], fill=(255, 235, 190)); d.rectangle([x - 10, 140, x + 46, 156], fill=(255, 220, 140))
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    for i in range(9):
        x = i * 170 - 40; od.ellipse([x, 500, x + 260, 640], fill=(255, 255, 255, 235))
    img.paste(ov, (0, 0), ov)


def el_text(img, d, t, u, p, D):
    t0, t1 = p.get("t0", 0), p.get("t1", 99)
    if t0 <= t <= t1:
        a = min(1, (t - t0) / 0.6, (t1 - t) / 0.6) if t1 < 99 else min(1, (t - t0) / 0.6)
        im = text_img(p["text"], p.get("size", 90), tuple(p.get("fill", (255, 225, 110))), sw=p.get("sw", 8), maxw=1150)
        if a < 1: im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, a))))
        paste_c(img, im, W / 2, p.get("y", 200))


EL = {k[3:]: v for k, v in globals().items() if k.startswith("el_")}


def render_scene(sc, t, D):
    img = sky_img(sc.get("sky", "day")).copy(); d = ImageDraw.Draw(img); u = max(0.0, min(1.0, t / max(D, 0.1)))
    for name, p in sc.get("els", []):
        EL[name](img, d, t, u, p, D); d = ImageDraw.Draw(img)
    return img


# ------------------------------------------------------------ audio
def tone(freq, dur, amp=1.0, decay=3.0, harm=((1, 1.0), (2, 0.5), (3, 0.3), (4, 0.15))):
    t = np.arange(int(SR * dur)) / SR; w = np.zeros_like(t)
    for h, a in harm: w += a * np.sin(2 * np.pi * freq * h * t)
    return w * np.exp(-decay * t) * amp / 2


def drone(total):
    out = np.zeros(int(total * SR) + 5 * SR); seq = [196.0, 261.63, 261.63, 130.81]; t, i = 0.0, 0
    while t < total:
        w = tone(seq[i % 4], 4.0, 0.06, 1.0); s = int(t * SR); out[s:s + len(w)] += w[: len(out) - s]; t += 1.1; i += 1
    t = np.arange(len(out)) / SR; out += 0.02 * np.sin(2 * np.pi * 130.81 * t) * (0.8 + 0.2 * np.sin(t * 0.7))
    return out[: int(total * SR)]


def bell(freq=880, dur=2.5, amp=0.18):
    return tone(freq, dur, amp, 1.8, ((1, 1.0), (2.76, 0.5), (5.4, 0.25)))


def to44(path):
    with wave.open(path) as w:
        sr, n = w.getframerate(), w.getnframes(); x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float64) / 32768
    return np.interp(np.arange(int(len(x) * SR / sr)) / SR, np.arange(len(x)) / sr, x)


# ------------------------------------------------------------ main
def build(spec, still_only=False):
    os.makedirs(OUT, exist_ok=True); work = "/tmp/story_work"; os.makedirs(work, exist_ok=True)
    scenes = spec["scenes"]; sid = spec["id"]
    durs = [tts_hi.speak(sc["text"], f"{work}/v{i}.wav", speed=spec.get("speed", 135), pitch=spec.get("pitch", 62)) for i, sc in enumerate(scenes)]
    lead, tail = 0.5, 0.7
    starts, tcur = [], 0.0
    for dv in durs: starts.append(tcur); tcur += lead + dv + tail
    total = tcur + 1.5
    scene_len = [lead + dv + tail for dv in durs]; scene_len[-1] += 1.5
    print("scene durations", [round(x, 1) for x in durs], "total", round(total, 1), "s")

    # ---- stills for checking
    if still_only:
        for i, sc in enumerate(scenes):
            img = render_scene(sc, scene_len[i] * 0.55, scene_len[i]); img.save(f"{OUT}/{sid}_s{i:02d}.png")
        return total

    # ---- audio
    n = int(total * SR) + SR; voice = np.zeros(n)
    for i, st in enumerate(starts):
        v = to44(f"{work}/v{i}.wav"); a = int((st + lead) * SR); voice[a:a + len(v)] += v[: n - a]
    voice *= 0.85 / max(1e-6, np.abs(voice).max())
    mus = np.zeros(n); dr = drone(total); mus[: len(dr)] += dr
    b = bell(); mus[: len(b)] += b; e = int((total - 3.5) * SR); mus[e:e + len(b)] += b[: n - e]
    mix = np.clip((voice + mus) / max(1.0, np.abs(voice + mus).max()) * 0.95, -1, 1)
    wavp = f"{work}/mix.wav"
    with wave.open(wavp, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); st16 = (mix[: int(total * SR)] * 32767).astype(np.int16)
        w.writeframes(np.column_stack([st16, st16]).tobytes())

    # ---- captions (4-word chunks)
    chunks = []
    for i, sc in enumerate(scenes):
        words = sc["text"].split(" "); groups = [" ".join(words[k:k + 4]) for k in range(0, len(words), 4)]
        wts = [len(g) for g in groups]; tw = sum(wts); t0 = starts[i] + lead
        for gi, g in enumerate(groups):
            dd = durs[i] * wts[gi] / tw; chunks.append((t0, t0 + dd + (0.2 if gi == len(groups) - 1 else 0), text_img(g, 50, (255, 255, 255), sw=6, maxw=1150))); t0 += dd

    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wavp, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                           "-shortest", f"{OUT}/{sid}.mp4"], stdin=subprocess.PIPE)
    band = Image.new("RGBA", (W, 150), (0, 0, 0, 0)); bd = ImageDraw.Draw(band)
    for y in range(150): bd.line([(0, y), (W, y)], fill=(0, 0, 0, int(150 * y / 150)))
    frames = int(total * FPS); si = 0
    for fi in range(frames):
        t = fi / FPS
        while si + 1 < len(starts) and t >= starts[si + 1]: si += 1
        lt = t - starts[si]; img = render_scene(scenes[si], lt, scene_len[si])
        if si > 0 and lt < XF:
            pt = t - starts[si - 1]; prev = render_scene(scenes[si - 1], pt, scene_len[si - 1]); img = Image.blend(prev, img, lt / XF)
        if t > total - 1.2: img = Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), min(1, (t - (total - 1.2)) / 1.0))
        img.paste(band, (0, H - 150), band)
        for a, b2, im in chunks:
            if a <= t < b2: paste_c(img, im, W / 2, H - 70)
        ff.stdin.write(img.tobytes())
    ff.stdin.close(); ff.wait(); print("done", f"{OUT}/{sid}.mp4", round(total, 1))
    return total


if __name__ == "__main__":
    sp = json.load(open(sys.argv[1], encoding="utf-8"))
    build(sp, still_only=("--stills" in sys.argv))
