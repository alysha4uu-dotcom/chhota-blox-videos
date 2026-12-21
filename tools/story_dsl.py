"""Compact story script format (.story) -> episode spec.

File header lines start with '#':   #id ramayan_ep01   #title ...   #speed 165   #thumb {json}
Each scene is ONE line with four fields separated by '|':

    LOCATION[/SKY] | CAST | OPTIONS | HINDI NARRATION

CAST: space-separated characters.  kind[:mood[:act]][@x[>x2]][*size][+item][^][<] with a leading ! for the speaker.
    kind  = ram sita lakshman hanuman ravan dashrath ... (see CAST in engine/player/toon-player.html), deer / bird / horse / elephant
    mood  = neutral happy laugh sad worried scared angry surprised smirk proud sleepy
    act   = stand talk walk run sit kneel pray point raise cheer bow hold sad wave hug fight think fall lie fly plead
    @x    = horizontal position 0..1280 (omit to spread automatically), @x>x2 walks across the scene
    *s    = size multiplier, +item = bow staff mace sword spear oar bowl diya sandals garland flower kalash scroll none
    ^ = back row (smaller, slightly higher), < = force flip.   Leave the field empty for no characters.
OPTIONS: ';' separated:  cam=in|out|left|right|close|still|shake   fx=petals,rays,flash,sparkle,rain,wind,birds,lamps,dark
    sfx=pop|chime|whoosh|riser|sub_drop|stamp|shutter (a sound effect at the scene start)  shake=1.2   hard=1 (hard cut)   focus=420 (zoom centre x)   el=name{json} (extra scenery element)   title=TEXT (big title text)
"""
import json, re


def parse_cast(spec):
    out = []
    for tok in spec.split():
        m = re.match(r"^(!)?([a-z_0-9]+)((?::[a-z]*){0,2})(.*)$", tok)
        if not m:
            raise ValueError("bad cast token: " + tok)
        say, kind, mm, tail = m.groups()
        parts = [x for x in mm.split(":")[1:]]
        ch = {"kind": kind}
        if len(parts) > 0 and parts[0]: ch["mood"] = parts[0]
        if len(parts) > 1 and parts[1]: ch["act"] = parts[1]
        if say: ch["say"] = True
        for k in re.finditer(r"@(-?\d+)(?:>(-?\d+))?|\*([\d.]+)|\+([a-z]+)|\^|<", tail):
            g = k.group(0)
            if g.startswith("@"):
                ch["x"] = int(k.group(1))
                if k.group(2) is not None: ch["x1"] = int(k.group(2))
            elif g.startswith("*"): ch["s"] = float(k.group(3))
            elif g.startswith("+"): ch["item"] = k.group(4)
            elif g == "^": ch["back"] = True
            elif g == "<": ch["flip"] = True
        out.append(ch)
    return out


def parse_scene(line):
    f = [x.strip() for x in line.split("|")]
    if len(f) != 4:
        raise ValueError("scene needs 4 fields: " + line[:80])
    loc, cast, opts, text = f
    sc = {"text": text}
    if "/" in loc: loc, sky = loc.split("/", 1); sc["sky"] = sky
    sc["loc"] = loc
    sc["cast"] = parse_cast(cast) if cast else []
    fx = []; els = []
    for o in [x.strip() for x in opts.split(";") if x.strip()]:
        k, _, v = o.partition("=")
        if k == "fx": fx += [x for x in v.split(",") if x]
        elif k == "cam": sc["cam"] = v
        elif k == "shake": sc["shake"] = float(v)
        elif k == "hard": sc["hardcut"] = True
        elif k == "sfx": sc["sfx"] = v
        elif k == "focus": sc["focus"] = float(v)
        elif k == "title":
            els.append(["text", {"text": v, "t0": .3, "t1": 6, "size": 96, "y": 190}])
        elif k == "el":
            name, js = re.match(r"^([a-z_]+)(\{.*\})?$", v).groups()
            els.append([name, json.loads(js) if js else {}])
        else: raise ValueError("unknown option: " + o)
    if fx: sc["fx"] = fx
    if els: sc["els"] = els
    return sc


def parse_story(path):
    spec = {"scenes": []}
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("//"): continue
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
