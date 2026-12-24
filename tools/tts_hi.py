"""Hindi text-to-speech for the video makers.

Primary: Kokoro (neural, offline after a one-time download from GitHub releases) with Hindi voices
  hm_psi / hm_omega (male), hf_alpha / hf_beta (female). Choose with the KOKORO_VOICE env var (default hm_psi).
Fallback: espeak-ng (robotic) if Kokoro cannot be loaded.
Needs:  pip install --break-system-packages kokoro-onnx soundfile espeakng-loader
"""
import os, re, ctypes, wave, urllib.request
import numpy as np

CACHE = os.path.expanduser("~/.cache/kokoro")
BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = {"kokoro-v1.0.onnx": 325532387, "voices-v1.0.bin": 28214398}
VOICE = os.environ.get("KOKORO_VOICE", "hm_psi")
SAMPLE_RATE = 24000
_kokoro = None
_espeak = None

# Punctuation to drop before synthesis. kokoro-onnx's phonemizer call uses
# preserve_punctuation=True internally, and whether these marks come out as
# silence or get audibly spoken ("comma", "dot") has flipped across
# kokoro-onnx releases (unpinned in requirements) and differs for the
# Hindi "hi" voice specifically. Rather than depend on that upstream
# behaviour, strip punctuation ourselves so it can never be voiced -- the
# per-line LEAD/TAIL silence padding in build_shots_episode.py already gives
# a natural pause between narration lines.
_PUNCT_RE = re.compile(r"[,.।॥!?;:\"'“”‘’()\[\]{}\-–—_#]")


def _sanitize(text):
    t = _PUNCT_RE.sub(" ", text)
    return re.sub(r"\s+", " ", t).strip()


def _ensure_models():
    os.makedirs(CACHE, exist_ok=True)
    for name, size in FILES.items():
        p = os.path.join(CACHE, name)
        if not os.path.exists(p) or os.path.getsize(p) != size:
            urllib.request.urlretrieve(BASE + name, p)
    return os.path.join(CACHE, "kokoro-v1.0.onnx"), os.path.join(CACHE, "voices-v1.0.bin")


def _load_kokoro():
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        m, v = _ensure_models()
        _kokoro = Kokoro(m, v)
    return _kokoro


def _write(path, audio, sr):
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
    return len(pcm) / sr


def speak(text, path, speed=148, pitch=70):
    """Write Hindi speech for `text` to a mono wav; returns duration in seconds.
    `speed` keeps the old espeak scale (words/min ~148 = normal); it is mapped to Kokoro's speed factor."""
    text = _sanitize(text)
    try:
        k = _load_kokoro()
        factor = max(0.7, min(1.2, speed / 148.0 * 0.95))
        samples, sr = k.create(text, voice=VOICE, speed=factor, lang="hi")
        return _write(path, np.asarray(samples, dtype=np.float64), sr)
    except Exception as e:  # fall back to the robotic voice rather than failing the video
        print("Kokoro unavailable, using espeak:", repr(e)[:200])
        return _speak_espeak(text, path, speed, pitch)


def _speak_espeak(text, path, speed, pitch):
    global _espeak
    import espeakng_loader
    if _espeak is None:
        buf = []
        class Event(ctypes.Structure):
            _fields_ = [("type", ctypes.c_int), ("unique_identifier", ctypes.c_uint), ("text_position", ctypes.c_int),
                        ("length", ctypes.c_int), ("audio_position", ctypes.c_int), ("sample", ctypes.c_int),
                        ("user_data", ctypes.c_void_p), ("id", ctypes.c_void_p)]
        CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.POINTER(Event))
        def cb(wav, n, ev):
            if wav and n > 0: buf.append(np.ctypeslib.as_array(wav, shape=(n,)).copy())
            return 0
        lib = ctypes.CDLL(espeakng_loader.get_library_path()); cbc = CB(cb)
        rate = lib.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0)
        lib.espeak_SetSynthCallback(cbc); lib.espeak_SetVoiceByName(b"hi")
        _espeak = (lib, buf, rate, cbc)
    lib, buf, rate, _ = _espeak
    buf.clear(); lib.espeak_SetParameter(1, speed, 0); lib.espeak_SetParameter(3, pitch, 0)
    data = text.encode("utf-8"); lib.espeak_Synth(data, len(data) + 1, 0, 0, 0, 1, None, None); lib.espeak_Synchronize()
    audio = np.concatenate(buf).astype(np.float64) / 32768 if buf else np.zeros(1)
    return _write(path, audio, rate)


if __name__ == "__main__":
    print(speak("नमस्ते दोस्तों! आज हम एक मज़ेदार चैलेंज करेंगे।", "/tmp/test_hi.wav"))
