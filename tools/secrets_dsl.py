"""Compact script format (.sdsl) for the "Secrets of the World & Universe" documentary series -> episode spec.

File header lines start with '#':   #id secrets_ep01   #title ...   #speed 170   #thumb {json}
Each scene is ONE line with three fields separated by '|':

    KIND | OPTIONS | HINDI NARRATION

KIND = title | hook | space | archive | map | data | timeline | quote | outro
OPTIONS: ';' separated key=value pairs. Common:
    cam=in|out|left|right|close|still|shake|auto   fx=dust,flash,darken,scan (comma list)
    shake=1.2   hard=1 (hard cut, no crossfade)   focus=960 (zoom centre x)   sfx=... (ignored here, kept for parity)
    title=TEXT   sub=TEXT   big=TEXT (huge stat word/number for kind=data)
    caseno=TEXT (archive file label)
    okind=planet|sun|blackhole|moon   ox=.. oy=.. orad=..   (space: the orb)
    nx=.. ny=.. nr=.. nx2=.. ny2=.. nr2=..            (space: nebula glow positions/radius)
    items=a,b,c,...                                    (timeline dot labels, in order)
    pts=x1,y1/x2,y2/x3,y3                              (map path points)
"""
import json, re

NUMERIC_KEYS = {"shake", "focus", "ox", "oy", "orad", "nx", "ny", "nr", "nx2", "ny2", "nr2"}


def parse_scene(line):
    f = [x.strip() for x in line.split("|")]
    if len(f) != 3:
        raise ValueError("scene needs 3 fields (KIND | OPTIONS | TEXT): " + line[:80])
    kind, opts, text = f
    sc = {"kind": kind, "text": text}
    for o in [x.strip() for x in opts.split(";") if x.strip()]:
        k, _, v = o.partition("=")
        if k == "fx":
            sc["fx"] = [x for x in v.split(",") if x]
        elif k == "hard":
            sc["hardcut"] = True
        elif k == "items":
            sc["items"] = [x for x in v.split(",") if x]
        elif k == "pts":
            sc["pts"] = [[float(a) for a in p.split(",")] for p in v.split("/") if p]
        elif k in NUMERIC_KEYS:
            sc[k] = float(v)
        elif k == "cam":
            sc["cam"] = v
        else:
            sc[k] = v  # title, sub, big, caseno, okind, ncol, sfx, ...
    return sc


def parse_story(path):
    spec = {"scenes": []}
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("#"):
            k, _, v = line[1:].partition(" ")
            spec[k] = json.loads(v) if k in ("thumb",) else (float(v) if k in ("speed",) else v.strip())
        else:
            spec["scenes"].append(parse_scene(line))
    return spec


if __name__ == "__main__":
    import sys
    s = parse_story(sys.argv[1])
    print(len(s["scenes"]), "scenes,", sum(len(x["text"]) for x in s["scenes"]), "chars")
