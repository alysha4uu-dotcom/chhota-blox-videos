"""Parser for the .shots episode format (image-generation + Ken Burns pipeline).

Format:

  #id ramayan_ep01
  #title <episode title>
  #voice hi-IN-Grant       (optional, defaults to tts_pollinations.VOICE)
  #bgm bento_warm
  #thumb {"image": "<prompt>", "hook": "...", "sub": "...", "badge": "..."}

  [shot]
  image: <detailed English prompt for the illustration>
  pan: in|out|left|right|static      (optional, default: auto-picked per shot index)
  ! <Hindi line 1>
  <Hindi line 2>
  ...
  [shot]
  ...

Lines starting with "!" are flagged as more emphatic/emotional (kept for future use, e.g. a
slightly different caption emphasis); currently rendered the same as plain lines. Blank lines and
lines starting with // are ignored. Each non-empty, non-directive line inside a [shot] block is one
narration line -> one voice clip -> one caption.
"""
import json


def parse_shots(path):
    spec = {"speed": 165, "shots": []}
    shot = None
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            s = line.strip()
            if not s or s.startswith("//"):
                continue
            if s.startswith("#id"):
                spec["id"] = s.split(None, 1)[1].strip()
            elif s.startswith("#title"):
                spec["title"] = s.split(None, 1)[1].strip()
            elif s.startswith("#voice"):
                spec["voice"] = s.split(None, 1)[1].strip()
            elif s.startswith("#bgm"):
                spec["bgm"] = s.split(None, 1)[1].strip()
            elif s.startswith("#thumb"):
                spec["thumb"] = json.loads(s.split(None, 1)[1].strip())
            elif s == "[shot]":
                shot = {"image": None, "pan": None, "lines": []}
                spec["shots"].append(shot)
            elif s.startswith("image:"):
                shot["image"] = s.split(":", 1)[1].strip()
            elif s.startswith("pan:"):
                shot["pan"] = s.split(":", 1)[1].strip()
            else:
                text = s[1:].strip() if s.startswith("!") else s
                shot["lines"].append(text)
    if "id" not in spec:
        raise ValueError(f"{path}: missing #id")
    for i, sh in enumerate(spec["shots"]):
        if not sh["image"]:
            raise ValueError(f"{path}: shot {i + 1} has no image: prompt")
        if not sh["lines"]:
            raise ValueError(f"{path}: shot {i + 1} has no narration lines")
    return spec
