"""Hindi text-to-speech via Pollinations (gen.pollinations.ai), Microsoft MAI-Voice-2.1.

Native Hindi voices (not an English engine stretched to read Hindi): hi-IN-Arjun, hi-IN-Dhruv,
hi-IN-Grant, hi-IN-Harper, hi-IN-Kavya, hi-IN-Priya. Default hi-IN-Grant (chosen by the owner, Dec 26,
after comparing it against Kokoro hm_psi/hm_omega -- Kokoro's Hindi support sounded fast and
unnaturally "stretchy" regardless of its own speed knob, which turned out to be a model-quality
limitation, not a tuning problem, so this real multilingual voice replaces Kokoro as of ep02).

Needs: POLLINATIONS_API_KEY in the environment (loaded from .env by the caller), network access to
gen.pollinations.ai, and ffmpeg (to convert the returned mp3 to wav for the rest of the pipeline).

Text sanitization (Dec 26 findings -- read before touching `sanitize()`):
  - "..." (ellipsis) makes this voice insert a long dramatic pause (~5s on one short line in
    testing) -- collapsed to a single "." here, but also avoid writing "..." in new .shots files.
  - The Hindi danda "।"/"॥" confused this model's text normalizer and added extra junk/gibberish;
    swapping it for a plain "." fixed it cleanly in every test. Converted here automatically.
  - A comma joining two long independent clauses in one sentence ("X hai, Y hai.") reliably
    produced gibberish and mispronounced nearby words in testing; splitting into two sentences
    with a period fixed it every time. A short list-style comma ("sat, raj aur tam") was fine.
    Since telling the two apart automatically is unreliable, every comma is converted to a period
    here -- slightly more clipped pacing, but zero gibberish risk. When *writing* new .shots
    narration, still prefer short sentences over long comma-joined ones in the first place.
  - A lone "ॐ" symbol is spelled out phonetically ("ओम") -- TTS engines generally mishandle a bare
    symbol with no phonetic transliteration of their own.
  - Nukta letters (ज़, ख़, फ़, etc.) tested clean in isolation -- not sanitized, no need to avoid them
    in scripts.
"""
import os, re, subprocess, time, urllib.request, urllib.error, json

ENDPOINT = "https://gen.pollinations.ai/v1/audio/speech"
MODEL = "microsoft/mai-voice-2.1"
VOICE = os.environ.get("POLLINATIONS_VOICE", "hi-IN-Grant")

_QUOTE_BRACKET_RE = re.compile(r"[\"'\u201c\u201d\u2018\u2019()\[\]{}_#*~`]")
_DASH_RE = re.compile(r"[–—]")
_DANDA_RE = re.compile(r"[।॥]")
_ELLIPSIS_RE = re.compile(r"\.{2,}")
_BANG_Q_RE = re.compile(r"([!?])\1+")
_WS_RE = re.compile(r"\s+")


def sanitize(text):
    """Clean narration text before it reaches the TTS API -- see module docstring for why each
    rule exists. Keeps ordinary sentence punctuation (., !, ?) which this voice paces naturally;
    only touches the specific patterns proven to cause gibberish or mispronunciation."""
    t = text.replace("ॐ", "ओम")
    t = _DANDA_RE.sub(".", t)
    t = t.replace(",", ".")  # clause-joining commas caused gibberish; list commas were fine too,
    # but distinguishing the two reliably isn't worth the risk -- see docstring.
    t = _ELLIPSIS_RE.sub(".", t)
    t = _BANG_Q_RE.sub(r"\1", t)
    t = _QUOTE_BRACKET_RE.sub("", t)
    t = _DASH_RE.sub(".", t)
    t = _WS_RE.sub(" ", t).strip()
    return t


def _api_key():
    key = os.environ.get("POLLINATIONS_API_KEY")
    if not key:
        raise RuntimeError("POLLINATIONS_API_KEY is not set (load it from the repo's .env)")
    return key


def _fetch_mp3(text, tries=4):
    text = sanitize(text)
    body = json.dumps({"model": MODEL, "voice": VOICE, "input": text}).encode("utf-8")
    last = None
    for i in range(tries):
        req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
            "Authorization": f"Bearer {_api_key()}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 402, 500, 502, 503):
                time.sleep(2 * (i + 1)); continue
            raise
        except urllib.error.URLError as e:
            last = e; time.sleep(2 * (i + 1))
    raise RuntimeError(f"Pollinations TTS failed after {tries} tries: {last}")


def speak(text, path, speed=None, pitch=None):
    """Write Hindi speech for `text` to a mono wav at `path`; returns duration in seconds.
    `speed`/`pitch` accepted for call-signature compatibility with tts_hi.speak but currently ignored
    (MAI-Voice-2.1 doesn't take them over this endpoint)."""
    mp3 = path + ".mp3"
    data = _fetch_mp3(text)
    with open(mp3, "wb") as f:
        f.write(data)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp3, "-ac", "1", path], check=True)
    os.remove(mp3)
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                           "-of", "default=noprint_wrappers=1:nokey=1", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


if __name__ == "__main__":
    d = speak("नमस्ते दोस्तों! आज से शुरू होती है एक बहुत पुरानी, बहुत खास कहानी।", "/tmp/test_pollinations.wav")
    print("duration", d)
