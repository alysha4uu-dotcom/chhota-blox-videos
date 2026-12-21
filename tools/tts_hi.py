"""Offline Hindi text-to-speech using the espeak-ng library bundled in pip's espeakng_loader."""
import ctypes, wave
import numpy as np
import espeakng_loader

_lib = ctypes.CDLL(espeakng_loader.get_library_path())
_AUDIO_SYNC = 2          # AUDIO_OUTPUT_SYNCHRONOUS
_EV_LIST_TERMINATED = 0
_buf = []

class Event(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("unique_identifier", ctypes.c_uint),
                ("text_position", ctypes.c_int), ("length", ctypes.c_int),
                ("audio_position", ctypes.c_int), ("sample", ctypes.c_int),
                ("user_data", ctypes.c_void_p), ("id", ctypes.c_void_p)]

CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.POINTER(Event))

def _cb(wav, n, ev):
    if wav and n > 0:
        _buf.append(np.ctypeslib.as_array(wav, shape=(n,)).copy())
    return 0

_cb_c = CB(_cb)
_lib.espeak_Initialize.restype = ctypes.c_int
_rate = _lib.espeak_Initialize(_AUDIO_SYNC, 0, espeakng_loader.get_data_path().encode(), 0)
_lib.espeak_SetSynthCallback(_cb_c)
_lib.espeak_SetVoiceByName(b"hi")
SAMPLE_RATE = _rate


def speak(text, path, speed=150, pitch=70):
    """Write Hindi speech for `text` to a mono 16-bit wav; returns duration in seconds."""
    _buf.clear()
    _lib.espeak_SetParameter(1, speed, 0)   # espeakRATE
    _lib.espeak_SetParameter(3, pitch, 0)   # espeakPITCH
    data = text.encode("utf-8")
    _lib.espeak_Synth(data, len(data) + 1, 0, 0, 0, 1, None, None)  # espeakCHARS_UTF8=1
    _lib.espeak_Synchronize()
    audio = np.concatenate(_buf) if _buf else np.zeros(1, dtype=np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SAMPLE_RATE)
        w.writeframes(audio.astype(np.int16).tobytes())
    return len(audio) / SAMPLE_RATE


if __name__ == "__main__":
    d = speak("नमस्ते दोस्तों! आज हम रोब्लॉक्स में एक मज़ेदार चैलेंज करेंगे।", "/tmp/test_hi.wav")
    print("duration", d, "rate", SAMPLE_RATE)
