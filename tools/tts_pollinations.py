"""Hindi text-to-speech via Pollinations (gen.pollinations.ai), Microsoft MAI-Voice-2.1.

Native Hindi voices (not an English engine stretched to read Hindi): hi-IN-Arjun, hi-IN-Dhruv,
hi-IN-Grant, hi-IN-Harper, hi-IN-Kavya, hi-IN-Priya. Default hi-IN-Grant (chosen by the owner).

Needs: POLLINATIONS_API_KEY in the environment (loaded from .env by the caller), network access to
gen.pollinations.ai, and ffmpeg (to convert the returned mp3 to wav for the rest of the pipeline).
"""
import os, subprocess, time, urllib.request, urllib.error, json

ENDPOINT = "https://gen.pollinations.ai/v1/audio/speech"
MODEL = "microsoft/mai-voice-2.1"
VOICE = os.environ.get("POLLINATIONS_VOICE", "hi-IN-Grant")


def _api_key():
    key = os.environ.get("POLLINATIONS_API_KEY")
    if not key:
        raise RuntimeError("POLLINATIONS_API_KEY is not set (load it from the repo's .env)")
    return key


def _fetch_mp3(text, tries=4):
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
