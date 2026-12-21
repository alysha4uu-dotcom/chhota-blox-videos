# How to write an episode (cartoon series)

An episode is ONE text file `series/<series>/epNN.story` (format and all cast, mood, act and location names are in `tools/story_dsl.py` and
`engine/player/toon-player.html`: `CAST`, `LOC`). Look at `series/ramayan/ep01.story` as the worked example.

    #id ramayan_epNN
    #title रामायण भाग N: <title>
    #speed 165
    #bgm bento_warm
    #thumb {"loc":"palace","sky":"sunrise","cast":"baby_ram:laugh:stand@940*1.9 dashrath:happy:stand@1130*1.1","hook":"line1\nline2","sub":"रामायण भाग N","badge":"नई कहानी"}
    LOCATION[/SKY] | CAST | OPTIONS | HINDI NARRATION       (one line per scene)

Locations: palace gate court hall room bedroom garden street yajna ashram forest deepforest hut river ganga sea lankashore lanka lankahall
mountain cave battle night sky heaven plain.  Skies: dawn sunrise day bright blue dusk night deep golden gray storm heaven.

Rules: 100 to 110 scenes, 10,000 to 10,500 Devanagari characters in total, one or two sentences (80 to 130 characters) per scene.
Scene sequence: hook line, title card, recap (not in episode 1), story, cliffhanger, "अगली कड़ी में" teaser, like/subscribe line with the cast waving.
Use '!' to mark the speaking character (its mouth follows the voice). Keep 1 to 4 characters per scene, vary moods and acts, use `*1.1` to `*1.3`
for close-ups with `cam=in` or `cam=close`. Respect: gods and sages get calm kind faces; no graphic violence.

Build: `python3 tools/build_episode.py series/ramayan/epNN.story --check` (voice + length check, needs >= 910 s), then `--stills` (a still of every scene
in $STORY_OUT, make contact sheets and fix anything odd), then the full build (video, audio mastered to -14 LUFS, thumbnail).
