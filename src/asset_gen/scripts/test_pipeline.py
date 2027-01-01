#!/usr/bin/env python3
"""One-command REAL AI asset test, including exports, frames and Godot import."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
# Checkout root (…/asset-gen); godot-preview and tests/ live there.
ROOT = SCRIPT_DIR.parents[2]


def tool_home():
    return Path(os.environ.get("ASSET_GEN_HOME") or Path.home() / ".local/share/asset-gen")


def run(command, log=None):
    print("+", " ".join(map(str, command)), flush=True)
    if log:
        with log.open("w") as stream:
            result = subprocess.run(list(map(str, command)), cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
        content = log.read_text(errors="replace")
        print(content[-2500:], flush=True)
        if result.returncode or "SCRIPT ERROR:" in content or "ERROR:" in content:
            raise RuntimeError(f"Command failed; see {log}")
    else:
        subprocess.run(list(map(str, command)), cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset", default="player_jet")
    parser.add_argument("--quick", action="store_true", help="512 reconstruction and fewer/smaller frames; real models")
    args = parser.parse_args()
    config = json.loads((ROOT / "pipeline.json").read_text())
    catalog_path = ROOT / config["catalog"]
    if catalog_path.is_dir():
        shared = json.loads((catalog_path / "shared.json").read_text())
        catalog = {**shared, "assets": [json.loads(f.read_text()) for f in sorted(catalog_path.glob("*.json")) if f.name != "shared.json"]}
    else:
        catalog = json.loads(catalog_path.read_text())
    mesh_ids = {asset["id"] for asset in catalog["assets"] if asset["kind"] == "mesh"}
    if args.asset not in mesh_ids:
        parser.error("--asset must select one mesh asset from the catalog")
    if args.quick:
        config["output_dir"] = "output/test-assets"
        config["trellis"].update(pipeline_type="512", texture_size=1024, decimation_target=40000)
        config["blender"].update(frame_size=256, frames=12, samples=8,
                                  clips=["idle", "bank_left", "turntable"])
    test_root = ROOT / "output/test-runs"
    test_root.mkdir(parents=True, exist_ok=True)
    config_path = test_root / ("quick.json" if args.quick else "full.json")
    config_path.write_text(json.dumps(config, indent=2) + "\n")
    python = sys.executable
    tools = tool_home() / config["runtimes"]["tools_python"]
    prefix = [python, ROOT / "pipeline.py", "--config", config_path]
    run([*prefix, "doctor", "--deep"])
    run([*prefix, "run", "--asset", args.asset])
    directory = ROOT / config["output_dir"] / args.asset
    run([tools, SCRIPT_DIR / "verify_artifacts.py", directory])
    run([*prefix, "export-godot", "--asset", args.asset])
    binary = os.environ.get("GODOT_BIN", str(ROOT / "vendor/godot/Godot_v4.5.1-stable_linux.x86_64"))
    if not Path(binary).is_file():
        raise RuntimeError("Set GODOT_BIN to your Godot 4.5+ executable")
    run([binary, "--headless", "--path", ROOT / "godot-preview", "--editor", "--import"],
        test_root / "godot-import.log")
    run([binary, "--headless", "--path", ROOT / "godot-preview", "--script",
         ROOT / "tests/godot_asset_check.gd", "--", args.asset], test_root / "godot-playback.log")
    from datetime import datetime, timezone
    report = {"status": "passed", "asset": args.asset, "quick": args.quick,
              "asset_dir": str(directory), "completed_at": datetime.now(timezone.utc).isoformat()}
    (test_root / (args.asset + ("-quick" if args.quick else "-full") + "-report.json")).write_text(
        json.dumps(report, indent=2) + "\n")
    print("REAL_PIPELINE_TEST_PASSED", directory)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print(f"TEST FAILED: {error}", file=sys.stderr)
        sys.exit(1)
