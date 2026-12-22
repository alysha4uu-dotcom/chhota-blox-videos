#!/usr/bin/env python3
"""Build a vertical YouTube Shorts teaser from a finished horizontal episode mp4.

Takes the episode's opening hook (first --hook seconds) and closing cliffhanger/CTA
(last --cliff seconds) -- which is exactly how every .shots episode is structured:
shot 1 is always the hook line, the final shot is always the cliffhanger + subscribe
CTA -- reframes both to 1080x1920 (blurred, scaled-up background + sharp centered
foreground, since the source is 16:9), stitches them together, and burns in a
"full episode in description" call-to-action over the last few seconds.

Usage: python3 tools/make_short_clip.py <episode.mp4> <out.mp4> [--hook 16] [--cliff 22]
"""
import argparse
import os
import subprocess


def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def vertical_filter():
    # blurred, scaled-up background (fills 1080x1920) + sharp foreground centered
    return (
        "[0:v]split=2[bg][fg];"
        "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=28[bgb];"
        "[fg]scale=1080:-2[fgs];"
        "[bgb][fgs]overlay=(W-w)/2:(H-h)/2[v]"
    )


def run(cmd):
    subprocess.run(cmd, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode")
    ap.add_argument("out")
    ap.add_argument("--hook", type=float, default=16.0)
    ap.add_argument("--cliff", type=float, default=22.0)
    args = ap.parse_args()

    dur = probe_duration(args.episode)
    hook_end = min(args.hook, dur / 2)
    cliff_start = max(dur - args.cliff, hook_end)

    work = os.path.dirname(os.path.abspath(args.out)) or "."
    hook_clip = os.path.join(work, "_short_hook.mp4")
    cliff_clip = os.path.join(work, "_short_cliff.mp4")
    vert_hook = os.path.join(work, "_short_hook_v.mp4")
    vert_cliff = os.path.join(work, "_short_cliff_v.mp4")
    vert_cliff_cta = os.path.join(work, "_short_cliff_cta.mp4")
    concat_list = os.path.join(work, "_short_concat.txt")

    run(["ffmpeg", "-y", "-v", "error", "-i", args.episode, "-t", f"{hook_end:.2f}",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", hook_clip])
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{cliff_start:.2f}", "-i", args.episode,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", cliff_clip])

    for src, dst in ((hook_clip, vert_hook), (cliff_clip, vert_cliff)):
        run(["ffmpeg", "-y", "-v", "error", "-i", src, "-filter_complex", vertical_filter(),
             "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-c:a", "aac", dst])

    cliff_dur = probe_duration(vert_cliff)
    cta_start = max(cliff_dur - 3.0, 0)
    drawtext = (
        "drawtext=fontfile=/usr/share/fonts/truetype/freefont/FreeSansBold.ttf:"
        "text='FULL EPISODE - LINK IN DESCRIPTION':fontcolor=white:fontsize=40:"
        "x=(w-text_w)/2:y=h-260:box=1:boxcolor=black@0.6:boxborderw=18:"
        f"enable='gte(t,{cta_start:.2f})'"
    )
    run(["ffmpeg", "-y", "-v", "error", "-i", vert_cliff, "-vf", drawtext,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy", vert_cliff_cta])

    with open(concat_list, "w") as f:
        f.write(f"file '{os.path.abspath(vert_hook)}'\n")
        f.write(f"file '{os.path.abspath(vert_cliff_cta)}'\n")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", concat_list,
         "-c", "copy", args.out])

    for p in (hook_clip, cliff_clip, vert_hook, vert_cliff, vert_cliff_cta, concat_list):
        try:
            os.remove(p)
        except OSError:
            pass

    print("done", args.out, round(probe_duration(args.out), 1), flush=True)


if __name__ == "__main__":
    main()
