#!/usr/bin/env -S uv run --script
# /// script
# dependencies = ["pillow"]
# ///
"""Contact sheet of a video's frames, each stamped with its time in seconds.

Usage: uv run --script video_sheet.py <video> <out.jpg> <time>... [--range START STOP STEP]
           [--cols 4] [--width 480] [--crop W:H:X:Y]

Needs ffmpeg on PATH. The stamp is drawn here because ffmpeg's drawtext crashes in some builds.
"""
import argparse
import io
import subprocess

from PIL import Image, ImageDraw


def frame(video: str, time: float, width: int, crop: str | None) -> Image.Image:
    filters = (f"crop={crop}," if crop else "") + f"scale={width}:-1"
    png = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", str(time), "-i", video, "-frames:v", "1", "-vf", filters,
         "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True).stdout
    if not png:
        raise SystemExit(f"no frame at {time}s")
    image = Image.open(io.BytesIO(png)).convert("RGB")
    ImageDraw.Draw(image).text((8, 8), f"{time:g}", fill="yellow", font_size=28, stroke_width=3, stroke_fill="black")
    return image


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("out")
    ap.add_argument("times", type=float, nargs="*")
    ap.add_argument("--range", type=float, nargs=3, metavar=("START", "STOP", "STEP"))
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--width", type=int, default=480)
    ap.add_argument("--crop")
    args = ap.parse_args()
    times = list(args.times)
    if args.range:
        start, stop, step = args.range
        times += [round(start + i * step, 3) for i in range(int((stop - start) / step + 1e-6) + 1)]
    if not times:
        ap.error("give times or --range")
    frames = [frame(args.video, t, args.width, args.crop) for t in times]
    height = frames[0].height
    sheet = Image.new("RGB", (args.cols * args.width, -(-len(frames) // args.cols) * height))
    for i, f in enumerate(frames):
        sheet.paste(f, (i % args.cols * args.width, i // args.cols * height))
    sheet.save(args.out, quality=88)
    print(f"{args.out}: {len(frames)} frames")


if __name__ == "__main__":
    main()
