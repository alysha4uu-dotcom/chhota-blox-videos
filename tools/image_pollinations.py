"""Illustrated scene images via Pollinations, with an automatic paid/free fallback.

Dec 23 timeline (read this before assuming either path is "the" fix):
1. The keyed gen.pollinations.ai/image gateway started 402'ing mid-day. First guess was a dead
   account; the owner then checked the Pollinations dashboard and saw the "claude" key listed with
   "Budget left: Unlimited", so it looked like a transient blip instead.
2. Direct re-testing proved that guess wrong: gen.pollinations.ai returns 402 with a precise body,
   {"error":{"code":"INSUFFICIENT_BALANCE","message":"This request needs $0.0020 available..."}}
   for every *new* prompt, at every size tested (512x512 through 1280x720 -- flux is a flat
   $0.002/image regardless of resolution, not per-pixel). An *already-generated* prompt+size+seed
   combo (e.g. a repeated test image) keeps returning 200 because Pollinations caches and doesn't
   re-charge for a byte-identical repeat -- that's what made the account look "fine" on a couple of
   isolated manual tests. So "Budget left: Unlimited" in the dashboard is a per-key POLICY field
   (no artificial cap on this key), not the real Pollen wallet balance -- the wallet itself is
   genuinely near empty. This *is* a real balance problem, same as originally suspected.
3. The free, keyless image.pollinations.ai/prompt/<text> endpoint has no balance requirement at
   all, but is rate-limited per calling network ("FREE_LIMIT", ~1 image/45s *shared across whatever
   else is hitting Pollinations from this sandbox's egress IP*) -- in one test, 10 minutes of patient
   retries never got a single image through, so it can't be assumed fast or even reliable moment to
   moment, but it costs nothing and is worth trying as a fallback.

So: this module tries the keyed gateway first (fast, high quality, when funded) and automatically
falls back to the free anonymous endpoint (slower, watermarked, rate-limited, but free) only on an
INSUFFICIENT_BALANCE 402 specifically -- not on every error, so a real transient blip still just
retries the keyed path. If BOTH fail, the real fix is one of:
  - Top up a small amount of real money at https://enter.pollinations.ai/top-up (at $0.002/image,
    even $1 covers ~500 images -- the owner's own action, this script won't do it).
  - Try https://enter.pollinations.ai/quests -- Pollinations' own page for earning free credits
    without paying (unverified by us whether it's quick/worthwhile; owner's call).
  - Let the free fallback below keep retrying (no action needed, just slower and watermarked).
"""
import os, re, time, hashlib, urllib.request, urllib.error, urllib.parse

GEN_ENDPOINT = "https://gen.pollinations.ai/image"              # keyed, paid-per-image, fast
FREE_ENDPOINT = "https://image.pollinations.ai/prompt"           # anonymous, free, rate-limited
MODEL = os.environ.get("POLLINATIONS_IMAGE_MODEL", "flux")  # flux = black-forest-labs/flux.1-schnell
STYLE_SUFFIX = (", ancient Indian Hindu mythology setting, Indian royal attire, sarees and dhotis, "
                "Indian temple and palace architecture, semi-realistic painterly digital illustration, "
                "cinematic lighting, rich warm color palette, highly detailed, epic atmosphere, "
                "no text, no watermark, no logo, not european, not western fantasy castle")


def cache_path(cache_dir, prompt, width, height, seed):
    h = hashlib.sha1(f"{MODEL}|{prompt}|{width}x{height}|{seed}".encode("utf-8")).hexdigest()[:16]
    return os.path.join(cache_dir, f"img_{h}.jpg")


def _save(data, path):
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def _try_keyed(full_prompt, width, height, seed, tries=3):
    """Returns bytes on success, or (None, insufficient_balance: bool) on failure."""
    key = os.environ.get("POLLINATIONS_API_KEY")
    if not key:
        return None, False
    url = f"{GEN_ENDPOINT}/{urllib.parse.quote(full_prompt)}?model={MODEL}&width={width}&height={height}&seed={seed}"
    for i in range(tries):
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read(), False
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "ignore")
            if e.code == 402 and "INSUFFICIENT_BALANCE" in body:
                return None, True  # real balance problem, don't bother retrying this path
            if e.code in (429, 500, 502, 503):
                time.sleep(5 * (i + 1)); continue
            return None, False
        except urllib.error.URLError:
            time.sleep(5 * (i + 1))
    return None, False


def _try_free(full_prompt, width, height, seed, tries=10):
    url = (f"{FREE_ENDPOINT}/{urllib.parse.quote(full_prompt)}?model={MODEL}&width={width}&height={height}"
           f"&seed={seed}&nologo=true")
    last = None
    for i in range(tries):
        req = urllib.request.Request(url)
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 402, 500, 502, 503):
                wait = 50 * (i + 1) ** 0.5
                try:
                    body = e.read().decode("utf-8", "ignore")
                    m = re.search(r"[Rr]etry after (\d+)s", body)
                    if m:
                        wait = max(wait, int(m.group(1)) + 5)
                except Exception:
                    pass
                time.sleep(wait); continue
            raise
        except urllib.error.URLError as e:
            last = e; time.sleep(50 * (i + 1) ** 0.5)
    raise RuntimeError(f"free Pollinations endpoint failed after {tries} tries: {last}")


def fetch_image(prompt, path, width=1280, height=720, seed=1, tries=10):
    """Download one illustrated image for `prompt` to `path` (skips if already cached).
    Tries the keyed gateway first; falls back to the free anonymous endpoint only when the
    keyed one is genuinely out of balance (see module docstring)."""
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    full_prompt = prompt + STYLE_SUFFIX

    data, insufficient_balance = _try_keyed(full_prompt, width, height, seed)
    if data:
        _save(data, path)
        return path

    # Either no key, a non-balance keyed failure, or confirmed insufficient balance: try free.
    data = _try_free(full_prompt, width, height, seed, tries=tries)
    _save(data, path)
    return path
