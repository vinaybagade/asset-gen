"""Validate GLB structure, budgets, visible RGBA frames and packed atlas pixels."""
import argparse
import json
from pathlib import Path
import struct

from PIL import Image, ImageChops


def glb(path):
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", data)
    assert magic == b"glTF" and version == 2 and length == len(data), path
    size, kind = struct.unpack_from("<II", data, 12)
    assert kind == 0x4E4F534A, path
    return json.loads(data[20:20 + size])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory
    report = json.loads((root / "mesh_report.json").read_text())
    counts = []
    for lod in report["lods"]:
        document = glb(root / lod["file"])
        count = sum(document["accessors"][primitive["indices"]]["count"] // 3
                    for mesh in document["meshes"] for primitive in mesh["primitives"])
        assert count == lod["triangles"] and 0 < count <= lod["budget"], lod
        assert not document.get("animations"), "Static model unexpectedly animated"
        counts.append(count)
    assert counts == sorted(counts, reverse=True)
    for clip in report["clips"]:
        document = glb(root / "animations" / f"{clip}.glb")
        assert document.get("animations"), f"No animation in {clip}"
        channels = [channel for animation in document["animations"] for channel in animation["channels"]]
        assert any(channel["target"]["path"] in ("rotation", "translation") for channel in channels)
        metadata = json.loads((root / "sheets" / f"{clip}.json").read_text())
        assert len(metadata["frames"]) == report["frames_per_clip"]
        with Image.open(root / "sheets" / f"{clip}.png") as sheet:
            for frame in metadata["frames"]:
                with Image.open(root / "frames" / clip / frame["file"]) as image:
                    assert image.mode == "RGBA"
                    alpha = image.getchannel("A")
                    assert alpha.getextrema()[0] == 0 and alpha.getextrema()[1] > 0, "Blank/opaque frame"
                    bbox = alpha.getbbox()
                    assert bbox[0] > 0 and bbox[1] > 0 and bbox[2] < image.width and bbox[3] < image.height, "Clipped frame"
                    cropped = sheet.crop((frame["x"], frame["y"], frame["x"] + frame["width"], frame["y"] + frame["height"]))
                    difference = ImageChops.difference(image, cropped)
                    assert all(channel.getextrema()[1] == 0 for channel in difference.split()), "Atlas mismatch"
        first = Image.open(root / "frames" / clip / "0001.png").convert("RGBA")
        visible_motion = False
        for frame in range(2, report["frames_per_clip"] + 1):
            with Image.open(root / "frames" / clip / f"{frame:04d}.png") as other:
                difference = ImageChops.difference(first, other.convert("RGBA"))
                visible_motion |= any(channel.getextrema()[1] > 0 for channel in difference.split())
        assert visible_motion, "Motion not visible"
    print(f"Verified {len(report['lods'])} GLBs, {len(report['clips'])} animated GLBs, "
          f"{len(report['clips']) * report['frames_per_clip']} RGBA frames and their atlases.")


if __name__ == "__main__":
    main()
