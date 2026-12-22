"""Illustrated scene images via Pollinations (gen.pollinations.ai), Flux.1-schnell.

Needs: POLLINATIONS_API_KEY in the environment, network access to gen.pollinations.ai and
image.pollinations.ai... actually only gen.pollinations.ai is used here (the keyed gateway).
"""
import os, time, hashlib, urllib.request, urllib.error, urllib.parse

ENDPOINT = "https://gen.pollinations.ai/image"
MODEL = os.environ.get("POLLINATIONS_IMAGE_MODEL", "flux")  # flux = black-forest-labs/flux.1-schnell
STYLE_SUFFIX = (", ancient Indian Hindu mythology setting, Indian royal attire, sarees and dhotis, "
                "Indian temple and palace architecture, semi-realistic painterly digital illustration, "
                "cinematic lighting, rich warm color palette, highly detailed, epic atmosphere, "
                "no text, no watermark, no logo, not european, not western fantasy castle")


def _api_key():
    key = os.environ.get("POLLINATIONS_API_KEY")
    if not key:
        raise RuntimeError("POLLINATIONS_API_KEY is not set (load it from the repo's .env)")
    return key


def cache_path(cache_dir, prompt, width, height, seed):
    h = hashlib.sha1(f"{MODEL}|{prompt}|{width}x{height}|{seed}".encode("utf-8")).hexdigest()[:16]
    return os.path.join(cache_dir, f"img_{h}.jpg")


def fetch_image(prompt, path, width=1280, height=720, seed=1, tries=4):
    """Download one illustrated image for `prompt` to `path` (skips if already cached)."""
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    full_prompt = prompt + STYLE_SUFFIX
    url = f"{ENDPOINT}/{urllib.parse.quote(full_prompt)}?model={MODEL}&width={width}&height={height}&seed={seed}"
    last = None
    for i in range(tries):
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {_api_key()}"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                data = r.read()
            tmp = path + ".part"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
            return path
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 402, 500, 502, 503):
                time.sleep(3 * (i + 1)); continue
            raise
        except urllib.error.URLError as e:
            last = e; time.sleep(3 * (i + 1))
    raise RuntimeError(f"Pollinations image generation failed after {tries} tries for prompt {prompt!r}: {last}")
