"""Run UniRig on raw.glb: skeleton prediction, skinning, then merge.

UniRig (VAST-AI-Research/UniRig) exposes three shell scripts:
  launch/inference/generate_skeleton.sh  (mesh -> skeleton FBX)
  launch/inference/generate_skin.sh      (skeleton FBX -> skinned FBX)
  launch/inference/merge.sh              (skinned FBX + mesh -> rigged GLB)
This worker chains them and copies the merged result to rigged.glb.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess


def tool_home():
    return Path(os.environ.get("ASSET_GEN_HOME") or Path.home() / ".local/share/asset-gen")


def run(repo, script, *args):
    command = ["bash", str(repo / "launch" / "inference" / script), *args]
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=repo, check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, required=True)
    args = parser.parse_args()
    job = json.loads(args.job.read_text())
    repo = tool_home() / "vendor" / "UniRig"
    for script in ("generate_skeleton.sh", "generate_skin.sh", "merge.sh"):
        if not (repo / "launch" / "inference" / script).is_file():
            raise RuntimeError(f"UniRig not installed at {repo}; run `asset-gen setup --component rig`")
    asset_dir = Path(job["asset_dir"])
    work = asset_dir / "rig"
    work.mkdir(parents=True, exist_ok=True)
    skeleton, skin, rigged = work / "skeleton.fbx", work / "skin.fbx", work / "rigged.glb"
    run(repo, "generate_skeleton.sh", "--input", str(asset_dir / "raw.glb"), "--output", str(skeleton))
    run(repo, "generate_skin.sh", "--input", str(skeleton), "--output", str(skin))
    run(repo, "merge.sh", "--source", str(skin), "--target", str(asset_dir / "raw.glb"), "--output", str(rigged))
    if not rigged.is_file():
        raise RuntimeError("UniRig merge produced no rigged.glb")
    shutil.copy2(rigged, asset_dir / "rigged.glb")
    print("RIG_COMPLETE", asset_dir / "rigged.glb")


if __name__ == "__main__":
    main()
