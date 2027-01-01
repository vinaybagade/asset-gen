"""Run Particulate on raw.glb and normalize its output into articulation.json.

Particulate (RuiningLi/particulate) predicts parts + kinematic structure
from a single static mesh: `infer.py --input_mesh <glb> --eval` writes
`pred.obj` + `pred.npz` under <output_dir>/eval. This worker runs that,
splits pred.obj into per-part OBJ files by face part id, and extracts joint
type/axis/pivot/range from pred.npz when recognizable keys are present
(otherwise joints are marked fixed and the report says so).
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


def tool_home():
    return Path(os.environ.get("ASSET_GEN_HOME") or Path.home() / ".local/share/asset-gen")


def find_key(keys, *fragments):
    for key in keys:
        lowered = key.lower()
        if all(fragment in lowered for fragment in fragments):
            return key
    return None


def parse_npz(path):
    """Best-effort extraction of joints from Particulate's pred.npz."""
    import numpy as np

    data = np.load(path, allow_pickle=True)
    keys = list(data.files)
    joints = []
    axis_key = find_key(keys, "axis")
    point_key = find_key(keys, "point") or find_key(keys, "pivot") or find_key(keys, "origin")
    range_key = find_key(keys, "range") or find_key(keys, "limit")
    type_key = find_key(keys, "type")
    parent_key = find_key(keys, "parent")
    if axis_key is None and point_key is None:
        return joints, {"npz_keys": keys, "note": "joint keys not recognized; all parts marked fixed"}
    count = len(data[axis_key]) if axis_key else len(data[point_key])
    for i in range(count):
        joint = {
            "type": str(data[type_key][i]) if type_key else "revolute",
            "axis": [float(v) for v in data[axis_key][i]] if axis_key else [0, 0, 1],
            "pivot": [float(v) for v in data[point_key][i]] if point_key else [0, 0, 0],
            "range": [float(v) for v in data[range_key][i]] if range_key else [0.0, 0.0],
            "parent": int(data[parent_key][i]) if parent_key else -1,
        }
        joints.append(joint)
    return joints, {"npz_keys": keys}


def read_obj(path):
    vertices, faces = [], []
    for line in Path(path).read_text().splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "v":
            vertices.append([float(v) for v in parts[1:4]])
        elif parts[0] == "f":
            faces.append([int(p.split("/")[0]) - 1 for p in parts[1:4]])
    return vertices, faces


def write_obj(path, vertices, faces):
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"v {v[0]} {v[1]} {v[2]}" for v in vertices]
    lines += [f"f {a + 1} {b + 1} {c + 1}" for a, b, c in faces]
    path.write_text("\n".join(lines) + "\n")


def split_parts(obj_path, part_ids):
    """Split a mesh into per-part OBJ files; returns list of part dicts."""
    import numpy as np

    vertices, faces = read_obj(obj_path)
    parts = []
    for part_id in sorted(set(int(v) for v in part_ids)):
        part_faces = [f for f, pid in zip(faces, part_ids) if int(pid) == part_id]
        if not part_faces:
            continue
        used = sorted({v for face in part_faces for v in face})
        remap = {old: new for new, old in enumerate(used)}
        write_obj(obj_path.parent / f"part_{part_id}.obj",
                  [vertices[v] for v in used],
                  [[remap[v] for v in face] for face in part_faces])
        centroid = np.mean([vertices[v] for v in used], axis=0)
        parts.append({"id": part_id, "mesh": f"part_{part_id}.obj",
                      "pivot": [float(v) for v in centroid]})
    return parts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, required=True)
    args = parser.parse_args()
    job = json.loads(args.job.read_text())
    repo = tool_home() / "vendor" / "Particulate"
    if not (repo / "infer.py").is_file():
        raise RuntimeError(f"Particulate not installed at {repo}; run `asset-gen setup --component articulate`")
    asset_dir = Path(job["asset_dir"])
    output_dir = asset_dir / "articulate"
    subprocess.run([sys.executable, str(repo / "infer.py"), "--input_mesh", str(asset_dir / "raw.glb"),
                    "--eval", "--output_dir", str(output_dir), "--no_strict", "--up_dir", "Z"],
                   cwd=repo, check=True)
    pred_obj = output_dir / "eval" / "pred.obj"
    pred_npz = output_dir / "eval" / "pred.npz"
    if not pred_obj.is_file():
        raise RuntimeError(f"Particulate produced no pred.obj under {output_dir / 'eval'}")
    joints, diagnostics = parse_npz(pred_npz) if pred_npz.is_file() else ([], {"note": "no pred.npz"})
    # Face part ids: try common key names, else treat the whole mesh as one part.
    import numpy as np

    part_ids = None
    if pred_npz.is_file():
        data = np.load(pred_npz, allow_pickle=True)
        for key in ("part_ids", "face_part", "part_label", "segmentation", "part_id"):
            if key in data.files:
                part_ids = data[key]
                break
    if part_ids is None:
        part_ids = np.zeros(len(read_obj(pred_obj)[1]), dtype=int)
    parts = split_parts(output_dir / "eval" / "pred.obj", part_ids)
    for index, part in enumerate(parts):
        joint = joints[index] if index < len(joints) else None
        if joint:
            part.update(joint)
        else:
            part.update({"type": "fixed", "axis": [0, 0, 1], "pivot": part["pivot"],
                         "range": [0.0, 0.0], "parent": -1})
    report = {"id": job["asset"]["id"], "source": "Particulate", "parts": parts, "diagnostics": diagnostics}
    (asset_dir / "articulation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"ARTICULATION_COMPLETE {len(parts)} parts")


if __name__ == "__main__":
    main()
