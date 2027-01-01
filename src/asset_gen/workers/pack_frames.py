"""Pack exact-sized transparent frame sequences into atlas + portable JSON."""
import argparse
import json
import math
from pathlib import Path


def pack(directory, output, expected, fps):
    from PIL import Image
    paths = sorted(directory.glob("*.png"))
    names = [f"{i:04d}.png" for i in range(1, expected + 1)]
    if [p.name for p in paths] != names:
        raise ValueError(f"Incomplete or stale frame sequence: {directory}")
    with Image.open(paths[0]) as image:
        width, height = image.size
    columns = math.ceil(math.sqrt(len(paths)))
    rows = math.ceil(len(paths) / columns)
    atlas = Image.new("RGBA", (columns * width, rows * height), (0, 0, 0, 0))
    frames = []
    for i, path in enumerate(paths):
        x, y = i % columns * width, i // columns * height
        with Image.open(path) as image:
            if image.size != (width, height):
                raise ValueError(f"Frame size mismatch: {path}")
            atlas.paste(image.convert("RGBA"), (x, y))
        frames.append({"file": path.name, "x": x, "y": y, "width": width, "height": height,
                       "duration_ms": 1000 / fps, "pivot": [0.5, 0.5]})
    output.mkdir(parents=True, exist_ok=True)
    atlas.save(output / f"{directory.name}.png")
    metadata = {"image": f"{directory.name}.png", "fps": fps, "columns": columns,
                "rows": rows, "frame_width": width, "frame_height": height, "frames": frames}
    (output / f"{directory.name}.json").write_text(json.dumps(metadata, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, required=True)
    args = parser.parse_args()
    job = json.loads(args.job.read_text())
    root = Path(job["asset_dir"])
    if job.get("animation") == "articulated":
        clips = ["articulated"]
    else:
        clips = job["blender"]["clips"] if job["asset"]["category"] == "aircraft" else ["turntable"]
    for clip in clips:
        pack(root / "frames" / clip, root / "sheets", job["blender"]["frames"], job["blender"]["fps"])


if __name__ == "__main__":
    main()
