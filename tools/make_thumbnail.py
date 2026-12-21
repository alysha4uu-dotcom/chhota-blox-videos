"""Eye-catching 1280x720 thumbnail for a story spec.
Spec field "thumb": {"sky": "...", "els": [[name, params], ...], "hook": "big Hindi hook (max ~25 chars/line, 2 lines)",
                     "sub": "small ribbon text", "badge": "short corner badge text"}
Usage: python tools/make_thumbnail.py specs/<id>.json  ->  $STORY_OUT/<id>_thumb.jpg (under 2 MB)
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageEnhance
import story_video as sv

W, H = sv.W, sv.H


def make(spec, out):
    th = spec["thumb"]
    img = sv.render_scene({"sky": th.get("sky", "sunrise"), "els": th["els"]}, th.get("t", 2.0), 10.0)
    img = ImageEnhance.Color(img).enhance(1.35); img = ImageEnhance.Contrast(img).enhance(1.12)
    # dark gradient at the top for legibility of the hook
    top = Image.new("RGBA", (W, 330), (0, 0, 0, 0)); td = ImageDraw.Draw(top)
    for y in range(330): td.line([(0, y), (W, y)], fill=(0, 0, 0, int(170 * (1 - y / 330))))
    img = img.convert("RGBA"); img.alpha_composite(top, (0, 0)); img = img.convert("RGB")
    # hook text: white first line colour split for punch
    lines = th["hook"].split("\n")
    y = 105 if len(lines) == 2 else 150
    for i, ln in enumerate(lines):
        t = sv.text_img(ln, 118 if len(ln) < 18 else 100, (255, 232, 40) if i == 0 else (255, 255, 255), sw=13, maxw=1200)
        sv.paste_c(img, t, W / 2, y + i * 135)
    d = ImageDraw.Draw(img)
    if th.get("sub"):
        r = sv.text_img(th["sub"], 56, (255, 255, 255), sw=0, maxw=900)
        bw, bh = r.width + 70, r.height + 8
        x0, y0 = 40, H - bh - 36
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=26, fill=(214, 30, 40), outline=(255, 255, 255), width=5)
        img.paste(r, (x0 + 35, y0 + 4), r)
    if th.get("badge"):
        cx, cy, rr = W - 120, H - 120, 92
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(255, 214, 0), outline=(255, 255, 255), width=6)
        b = sv.text_img(th["badge"], 44, (180, 20, 30), sw=0, maxw=150)
        sv.paste_c(img, b, cx, cy)
    img.save(out, "JPEG", quality=90)
    return out


if __name__ == "__main__":
    sp = json.load(open(sys.argv[1], encoding="utf-8"))
    out = os.path.join(sv.OUT, sp["id"] + "_thumb.jpg"); os.makedirs(sv.OUT, exist_ok=True)
    print(make(sp, out), os.path.getsize(out), "bytes")
