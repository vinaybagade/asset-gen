#!/usr/bin/env python3
"""Resumable FLUX -> TRELLIS.2 -> Blender asset pipeline (stdlib coordinator)."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent  # package dir: workers/, scripts/, *.json


def tool_home():
    """Where venvs and vendor/ live: never inside a game project.

    Override with ASSET_GEN_HOME (e.g. when several users share a machine).
    """
    return Path(os.environ.get("ASSET_GEN_HOME") or Path.home() / ".local/share/asset-gen")


def resolve_runtime(value):
    """Resolve a runtime path: .venv-*/ and vendor/ live under the tool home,
    other relative paths against the package root, absolute paths as-is."""
    path = Path(value).expanduser()
    if path.is_absolute():
        return path
    if path.parts and (path.parts[0].startswith(".venv-") or path.parts[0] == "vendor"):
        return tool_home() / path
    return ROOT / path


def resolve_output(value):
    """Output paths are relative to the caller's project directory."""
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


STAGES = ("reference", "mesh", "articulate", "rig", "blender", "pack", "cutout", "preset")
KIND_STAGES = {
    "image": ("reference",),
    "particle": ("reference", "cutout", "preset"),
}
ANIMATIONS = {"whole_object", "articulated", "rigged"}
CLIPS = {"idle", "bank_left", "bank_right", "pitch_up", "turntable"}


def read_json(path):
    return json.loads(Path(path).read_text())


def read_jsonc(path):
    """Read JSON allowing // and /* */ comments outside strings (asset files)."""
    text = Path(path).read_text()
    out, i, in_string, escape = [], 0, False, False
    while i < len(text):
        ch = text[i]
        if in_string:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            i += 1
        elif ch == '"':
            in_string = True
            out.append(ch)
            i += 1
        elif text[i:i + 2] == "//":
            while i < len(text) and text[i] != "\n":
                i += 1
        elif text[i:i + 2] == "/*":
            end = text.find("*/", i + 2)
            if end == -1:
                raise ValueError(f"{path}: unterminated /* comment")
            i = end + 2
        else:
            out.append(ch)
            i += 1
    return json.loads("".join(out))


def load_catalog(path):
    """Load a catalog: a directory of one JSON file per asset (each file's
    prompt is fully self-contained), or a single legacy catalog file."""
    path = Path(path)
    if not path.is_dir():
        return read_json(path)
    assets = []
    for file in sorted(path.glob("*.json")):
        asset = read_jsonc(file)
        if asset.get("id") != file.stem:
            raise ValueError(f"{file}: asset id {asset.get('id')!r} does not match file name {file.stem!r}")
        assets.append(asset)
    return {"assets": assets}


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def resolve(value, base=ROOT):
    path = Path(value).expanduser()
    return (base / path).resolve() if not path.is_absolute() else path.resolve()


def executable(value):
    # Preserve the venv/bin/python symlink: resolving it loses the environment.
    # .venv-*/ and vendor/ paths live under the tool home, not the package.
    if "/" not in value:
        return shutil.which(value) or value
    if Path(value).expanduser().is_absolute():
        return str(Path(value).expanduser())
    return str(resolve_runtime(value))


def validate_particle_config(cfg, identity):
    """Validate one particle preset block (config default or asset override)."""
    if not isinstance(cfg, dict):
        raise ValueError(f"{identity}: particle must be an object")
    if "preset" in cfg and not isinstance(cfg["preset"], str):
        raise ValueError(f"{identity}: particle.preset must be a string")
    if "amount" in cfg and (not isinstance(cfg["amount"], int) or cfg["amount"] <= 0):
        raise ValueError(f"{identity}: particle.amount must be a positive integer")
    if "lifetime" in cfg and (not isinstance(cfg["lifetime"], (int, float)) or cfg["lifetime"] <= 0):
        raise ValueError(f"{identity}: particle.lifetime must be positive")
    if "blending" in cfg and cfg["blending"] not in {"alpha", "additive"}:
        raise ValueError(f"{identity}: particle.blending must be 'alpha' or 'additive'")
    for key, length in (("direction", 3), ("gravity", 3), ("velocity", 2)):
        if key in cfg:
            value = cfg[key]
            if len(value) != length or not all(isinstance(v, (int, float)) for v in value):
                raise ValueError(f"{identity}: particle.{key} must contain {length} numbers")
    for key in ("scale_curve", "opacity_curve"):
        if key in cfg:
            curve = cfg[key]
            if len(curve) < 2 or any(len(p) != 2 or not all(isinstance(v, (int, float)) for v in p) for p in curve):
                raise ValueError(f"{identity}: particle.{key} must be a list of [t, value] pairs")
            if curve[0][0] != 0 or curve[-1][0] != 1 or any(b[0] < a[0] for a, b in zip(curve, curve[1:])):
                raise ValueError(f"{identity}: particle.{key} must span t=0 to t=1 in order")
            if key == "opacity_curve" and any(not 0 <= p[1] <= 1 for p in curve):
                raise ValueError(f"{identity}: particle.opacity_curve values must be within 0..1")


def validate(config, catalog):
    seen = set()
    for asset in catalog["assets"]:
        identity = asset["id"]
        if not re.fullmatch(r"[a-z][a-z0-9_]*", identity) or identity in seen:
            raise ValueError(f"Invalid or duplicate asset id: {identity!r}")
        seen.add(identity)
        if asset["kind"] not in {"mesh", "image", "particle"}:
            raise ValueError(f"Invalid asset kind: {identity}")
        if not asset.get("prompt") or not isinstance(asset["seed"], int):
            raise ValueError(f"A prompt and integer seed are required: {identity}")
        if asset["kind"] == "mesh" and asset.get("size_m", 0) <= 0:
            raise ValueError(f"size_m must be positive: {identity}")
        if asset.get("animation", "whole_object") not in ANIMATIONS:
            raise ValueError(f"{identity}: animation must be one of {sorted(ANIMATIONS)}")
        if asset.get("animation") in {"articulated", "rigged"} and asset["kind"] != "mesh":
            raise ValueError(f"{identity}: articulated/rigged animation requires kind mesh")
        if asset["kind"] == "particle":
            if not isinstance(asset.get("particle"), dict) or not asset["particle"].get("preset"):
                raise ValueError(f"{identity}: particle assets require a particle block with a preset")
            validate_particle_config(asset["particle"], identity)
        rotation = asset.get("rotation_deg", [0, 0, 0])
        if len(rotation) != 3 or not all(isinstance(v, (int, float)) for v in rotation):
            raise ValueError(f"rotation_deg must contain three numbers: {identity}")
        for dimension in ("width", "height"):
            value = asset.get(dimension, config["image"][dimension])
            if not isinstance(value, int) or value < 256 or value % 16:
                raise ValueError(f"{identity}: image dimensions must be multiples of 16 >= 256")
        if "lod_triangles" in asset:
            lods = asset["lod_triangles"]
            if not lods or any(not isinstance(v, int) or v < 4 for v in lods) or lods != sorted(lods, reverse=True):
                raise ValueError(f"{identity}: lod_triangles must be positive integers in descending order")
    render = config["blender"]
    if not 2 <= render["frames"] <= 240:
        raise ValueError("frames must be between 2 and 240")
    if render["fps"] <= 0 or render["frame_size"] < 32 or render["samples"] < 1:
        raise ValueError("Invalid render fps, frame_size or samples")
    if not render["clips"] or len(set(render["clips"])) != len(render["clips"]):
        raise ValueError("Clips must be nonempty and unique")
    if not set(render["clips"]) <= CLIPS:
        raise ValueError("Unknown animation clip")
    lods = render["lod_triangles"]
    if not lods or any(v < 4 for v in lods) or lods != sorted(lods, reverse=True):
        raise ValueError("LOD triangle budgets must be positive and descending")
    if config["trellis"]["pipeline_type"] not in {"512", "1024", "1024_cascade", "1536_cascade"}:
        raise ValueError("Unsupported TRELLIS pipeline_type")
    if config["image"]["model"] == "black-forest-labs/FLUX.2-klein-4B" and config["image"]["steps"] != 4:
        raise ValueError("The distilled FLUX.2 Klein checkpoint uses four steps")
    for name, preset in config.get("particles", {}).items():
        validate_particle_config(preset, f"particles.{name}")


def make_job(config, catalog, asset, output=None):
    asset = dict(asset)
    for key in ("style_reference",):
        if asset.get(key):
            asset[key] = str(resolve(asset[key]))
            if not Path(asset[key]).is_file():
                raise ValueError(f"Missing {key}: {asset[key]}")
    image = dict(config["image"])
    image.update({k: asset[k] for k in ("width", "height") if k in asset})
    # Per-asset LOD budgets override the global ones when the mesh cannot
    # decimate to them (e.g. the runway's sheet-like TRELLIS reconstruction
    # floors at ~3.3k triangles for LOD2 regardless of decimation passes).
    blender = dict(config["blender"])
    if asset.get("lod_triangles"):
        blender["lod_triangles"] = list(asset["lod_triangles"])
    # Each asset's prompt is fully self-contained (style, framing, and
    # category requirements are written into the asset file itself).
    prompt = asset["prompt"]
    # Particle defaults come from pipeline.json, keyed by preset name; the
    # asset block overrides them field by field (mirrors lod_triangles above).
    particle = {}
    if asset["kind"] == "particle":
        particle = dict(config.get("particles", {}).get(asset["particle"]["preset"], {}))
        particle.update(asset["particle"])
    return {
        "asset": asset, "prompt": prompt, "image": image,
        "trellis": config["trellis"], "blender": blender, "particle": particle,
        "animation": asset.get("animation", "whole_object"),
        "background_model": config.get("background_model") or config["trellis"].get("background_model"),
        "asset_dir": str((output or resolve_output(config["output_dir"])) / asset["id"]),
        "trellis_repo": str(resolve_runtime(config["runtimes"]["trellis_repo"])),
    }


def stages_for(asset, requested):
    if asset["kind"] == "mesh":
        stages = ["reference", "mesh"]
        if asset.get("animation") == "articulated":
            stages.append("articulate")
        elif asset.get("animation") == "rigged":
            stages.append("rig")
        stages += ["blender"]
        if asset.get("animation") != "rigged":
            stages.append("pack")  # rigged assets have no motion clips yet
        allowed = tuple(stages)
    else:
        allowed = KIND_STAGES[asset["kind"]]
    if requested == "all":
        return allowed
    if requested not in allowed:
        raise ValueError(f"{asset['kind']} assets only support stages: {', '.join(allowed)}")
    return (requested,)


def outputs_for(job, stage):
    directory = Path(job["asset_dir"])
    if stage == "reference":
        return [directory / "reference.png"]
    if stage == "mesh":
        return [directory / "raw.glb"]
    if stage == "articulate":
        return [directory / "articulation.json"]
    if stage == "rig":
        return [directory / "rigged.glb"]
    if stage == "cutout":
        return [directory / "texture.png"]
    if stage == "preset":
        return [directory / "particle.json"]
    animation = job.get("animation", "whole_object")
    if stage == "blender" and animation == "rigged":
        return [directory / "model.glb", directory / "master.blend", directory / "mesh_report.json"]
    if stage == "blender" and animation == "articulated":
        return [directory / "model.glb", directory / "master.blend", directory / "mesh_report.json",
                directory / "animations" / "articulated.glb",
                *[directory / "frames" / "articulated" / f"{frame:04d}.png"
                  for frame in range(1, job["blender"]["frames"] + 1)]]
    clips = job["blender"]["clips"] if job["asset"]["category"] == "aircraft" else ["turntable"]
    if stage == "blender":
        paths = [directory / "model.glb", directory / "master.blend", directory / "mesh_report.json"]
        paths += [directory / f"lod_{i}.glb" for i in range(1, len(job["blender"]["lod_triangles"]))]
        paths += [directory / "animations" / f"{clip}.glb" for clip in clips]
        paths += [directory / "frames" / clip / f"{frame:04d}.png"
                  for clip in clips for frame in range(1, job["blender"]["frames"] + 1)]
        return paths
    if animation == "articulated":
        return [directory / "sheets" / "articulated.png", directory / "sheets" / "articulated.json"]
    return [directory / "sheets" / f"{clip}{suffix}"
            for clip in clips for suffix in (".png", ".json")]


def fingerprint(job, stage):
    directory = Path(job["asset_dir"])
    if stage == "reference":
        value = {"prompt": job["prompt"], "image": job["image"], "seed": job["asset"]["seed"]}
        reference = job["asset"].get("style_reference")
        if reference:
            value["style_reference"] = digest(reference)
        inputs = []
        worker = ROOT / "workers/flux_reference.py"
    elif stage == "mesh":
        value = {"trellis": job["trellis"], "seed": job["asset"]["seed"]}
        inputs = [directory / "reference.png"]
        worker = ROOT / "workers/trellis_mesh.py"
    elif stage == "blender":
        value = {"blender": job["blender"], "asset": job["asset"]}
        inputs = [directory / "raw.glb"]
        worker = ROOT / "workers/blender_assets.py"
    elif stage == "articulate":
        value = {"animation": job.get("animation"), "seed": job["asset"]["seed"]}
        inputs = [directory / "raw.glb"]
        worker = ROOT / "workers" / "articulate.py"
    elif stage == "rig":
        value = {"animation": job.get("animation"), "seed": job["asset"]["seed"]}
        inputs = [directory / "raw.glb"]
        worker = ROOT / "workers" / "rig.py"
    elif stage == "cutout":
        value = {"background_model": job.get("background_model"), "seed": job["asset"]["seed"]}
        inputs = [directory / "reference.png"]
        worker = ROOT / "workers/cutout.py"
    elif stage == "preset":
        value = {"particle": job.get("particle", {})}
        inputs = [directory / "texture.png"]
        worker = ROOT / "workers/make_particle_preset.py"
    else:
        value = {"frames": job["blender"]["frames"], "fps": job["blender"]["fps"]}
        inputs = sorted((directory / "frames").glob("*/*.png"))
        worker = ROOT / "workers/pack_frames.py"
    value["inputs"] = {str(p): digest(p) if p.is_file() else "missing" for p in inputs}
    value["worker"] = digest(worker)
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def reusable(job, stage):
    marker = Path(job["asset_dir"]) / "stages" / f"{stage}.json"
    if not marker.is_file():
        return False
    try:
        previous = read_json(marker)
        return previous["fingerprint"] == fingerprint(job, stage) and all(
            p.is_file() and previous["outputs"].get(str(p)) == digest(p)
            for p in outputs_for(job, stage)
        )
    except (KeyError, ValueError, OSError):
        return False


def image_model_cached(config):
    """True when the FLUX model is already in the local HF hub cache.

    Used to run the reference stage with HF_HUB_OFFLINE=1: every per-asset
    FLUX reload otherwise re-queries the Hub (file ETags + per-kernel
    publisher-trust checks), and a full catalog run exhausts the Hub's
    unauthenticated API quota (HTTP 429, 1000 requests / 5 minutes).
    First use (no cache) stays online so weights can download.
    """
    model = config["image"]["model"]
    hub_root = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub"
    return (hub_root / ("models--" + model.replace("/", "--"))).is_dir()


def command_for(config, job_path, stage):
    runtime = config["runtimes"]
    if stage == "blender":
        return [executable(runtime["blender"]), "--background", "--factory-startup",
                "--python-exit-code", "1", "--python", str(ROOT / "workers/blender_assets.py"),
                "--", "--job", str(job_path)]
    key, worker = {
        "reference": ("image_python", "flux_reference.py"),
        "mesh": ("trellis_python", "trellis_mesh.py"),
        "pack": ("tools_python", "pack_frames.py"),
        # BiRefNet (einops/kornia/timm) lives in the TRELLIS venv, which
        # already uses it for mesh preprocessing.
        "articulate": ("articulate_python", "articulate.py"),
        "rig": ("rig_python", "rig.py"),
        "cutout": ("trellis_python", "cutout.py"),
        "preset": ("tools_python", "make_particle_preset.py"),
    }[stage]
    return [executable(runtime[key]), str(ROOT / "workers" / worker), "--job", str(job_path)]


def execute(config, job, stage, force=False, dry_run=False, source=None):
    directory = Path(job["asset_dir"])
    label = f"{job['asset']['id']}: {stage}"
    if not force and source is None and reusable(job, stage):
        print(f"[reuse] {label}", flush=True)
        return
    command = command_for(config, directory / "job.json", stage)
    print(f"[run] {label}", flush=True)
    if dry_run:
        print("  " + (f"import {source}" if source else " ".join(command)))
        return
    for required in {"mesh": ["reference.png"], "blender": ["raw.glb"], "pack": ["mesh_report.json"],
                     "articulate": ["raw.glb"], "rig": ["raw.glb"],
                     "cutout": ["reference.png"], "preset": ["texture.png"]}.get(stage, []):
        if not (directory / required).is_file():
            if source and stage == "mesh":
                continue
            raise RuntimeError(f"{label}: missing {required}; run the preceding stage first")
    directory.mkdir(parents=True, exist_ok=True)
    write_json(directory / "job.json", job)
    (directory / "prompt.txt").write_text(job["prompt"] + "\n")
    marker = directory / "stages" / f"{stage}.json"
    marker.unlink(missing_ok=True)
    if source:
        from_target = directory / ("reference.png" if stage == "reference" else "raw.glb")
        if source.resolve() != from_target.resolve():
            shutil.copy2(source, from_target)
    else:
        if not Path(command[0]).is_file() and not shutil.which(command[0]):
            raise RuntimeError(f"Missing runtime {command[0]}; run `asset-gen setup --component "
                               + {"reference": "image", "mesh": "trellis", "pack": "tools", "blender": "tools",
                                  "cutout": "trellis", "preset": "tools",
                                  "articulate": "articulate", "rig": "rig"}[stage] + "`")
        log = directory / "logs" / f"{stage}.log"
        log.parent.mkdir(exist_ok=True)
        environment = dict(os.environ, PYTHONUNBUFFERED="1")
        if stage == "reference" and image_model_cached(config):
            environment["HF_HUB_OFFLINE"] = "1"
        cuda = resolve_runtime(config["runtimes"].get("cuda_home", "vendor/cuda-12.4"))
        if stage == "mesh" and (cuda / "bin/nvcc").is_file():
            environment["CUDA_HOME"] = str(cuda)
            environment["PATH"] = str(cuda / "bin") + os.pathsep + environment.get("PATH", "")
            environment["LD_LIBRARY_PATH"] = str(cuda / "lib64") + os.pathsep + environment.get("LD_LIBRARY_PATH", "")
        with log.open("w") as stream:
            process = subprocess.run(command, cwd=ROOT, env=environment,
                                     stdout=stream, stderr=subprocess.STDOUT)
        if process.returncode:
            tail = "\n".join(log.read_text(errors="replace").splitlines()[-18:])
            raise RuntimeError(f"{label} failed. Log: {log}\n{tail}")
    outputs = outputs_for(job, stage)
    missing = [str(p) for p in outputs if not p.is_file() or not p.stat().st_size]
    if missing:
        raise RuntimeError(f"{label}: expected outputs missing: {missing[:5]}")
    write_json(marker, {
        "fingerprint": fingerprint(job, stage),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "source": str(source) if source else " ".join(command),
        "outputs": {str(p): digest(p) for p in outputs},
    })
    print(f"[done] {label}", flush=True)


def export_godot(config, assets, target):
    # --project is relative to the caller's project directory, not the package.
    target = resolve_output(target)
    index = []
    for asset in assets:
        source = resolve_output(config["output_dir"]) / asset["id"]
        destination = target / "generated" / asset["id"]
        expected = source / {"mesh": "model.glb", "particle": "particle.json"}.get(asset["kind"], "reference.png")
        if not expected.is_file():
            raise RuntimeError(f"Missing output: {expected}")
        destination.mkdir(parents=True, exist_ok=True)
        if asset["kind"] == "mesh":
            for path in [source / "model.glb", *source.glob("lod_*.glb"), source / "mesh_report.json"]:
                shutil.copy2(path, destination / path.name)
            if (source / "animations").is_dir():
                shutil.copytree(source / "animations", destination / "animations", dirs_exist_ok=True)
        elif asset["kind"] == "particle":
            for name in ("texture.png", "particle.json"):
                if not (source / name).is_file():
                    raise RuntimeError(f"Missing output: {source / name}")
                shutil.copy2(source / name, destination / name)
        else:
            shutil.copy2(expected, destination / "reference.png")
        index.append({"id": asset["id"], "kind": asset["kind"], "category": asset["category"],
                      "resource": f"res://generated/{asset['id']}/{expected.name}"})
    # Merge catalog entries when exporting a subset a second time.
    index_path = target / "generated" / "catalog.json"
    previous = {a["id"]: a for a in read_json(index_path)} if index_path.is_file() else {}
    previous.update({a["id"]: a for a in index})
    write_json(index_path, list(previous.values()))
    print(f"Exported {len(index)} assets to {target / 'generated'}")


def doctor(config, deep=False):
    checks = {}
    for key in ("image_python", "trellis_python", "tools_python", "blender"):
        command = executable(config["runtimes"][key])
        checks[key] = Path(command).is_file() or bool(shutil.which(command))
    checks["trellis_repo"] = (resolve_runtime(config["runtimes"]["trellis_repo"]) / "trellis2").is_dir()
    checks["CUDA compiler (nvcc)"] = bool(shutil.which("nvcc") or
        (resolve_runtime(config["runtimes"].get("cuda_home", "vendor/cuda-12.4")) / "bin/nvcc").is_file() or
        (Path(os.environ.get("CUDA_HOME", "/usr/local/cuda")) / "bin/nvcc").is_file())
    for name, okay in checks.items():
        print(f"{'OK     ' if okay else 'MISSING'} {name}")
    print("Runtime paths are checked here; model weights download on the first AI run.")
    if deep and all(checks.values()):
        runtime = config["runtimes"]
        environment = dict(os.environ)
        cuda = resolve_runtime(runtime.get("cuda_home", "vendor/cuda-12.4"))
        environment["CUDA_HOME"] = str(cuda)
        environment["PATH"] = str(cuda / "bin") + os.pathsep + environment.get("PATH", "")
        environment["LD_LIBRARY_PATH"] = str(cuda / "lib64") + os.pathsep + environment.get("LD_LIBRARY_PATH", "")
        result = subprocess.run([executable(runtime["trellis_python"]), str(ROOT / "scripts/check_trellis.py"),
                                 "--repo", str(resolve_runtime(runtime["trellis_repo"]))], env=environment)
        checks["CUDA operations"] = result.returncode == 0
    return 0 if all(checks.values()) else 1


def run_setup(component="all", home=None):
    """Create venvs and vendor/ under the tool home, in dependency order."""
    home = (home or tool_home()).resolve()
    home.mkdir(parents=True, exist_ok=True)

    def step(script, *args):
        subprocess.run([sys.executable, str(ROOT / "scripts" / script), *args, "--home", str(home)],
                       check=True, cwd=ROOT)

    cuda_ready = (home / "vendor/cuda-12.4/bin/nvcc").is_file() or bool(shutil.which("nvcc"))
    steps = {
        "all": ["tools", "image", "cuda", "trellis"],
        "cuda": ["cuda"],
        "trellis": ["trellis"] if cuda_ready else ["cuda", "trellis"],
    }.get(component, [component])
    for name in steps:
        print(f"== setup: {name} (home: {home}) ==", flush=True)
        if name == "cuda":
            step("install_cuda.py")
        else:
            step("setup.py", "--component", name)
    print(f"Setup complete. Tool home: {home}")
    return 0


def model_status(config, download=False):
    """Report which model weights are already in the local HF cache."""
    hub_root = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub"
    models = {
        "image": config["image"]["model"],
        "trellis": config["trellis"]["model"],
        "background": config.get("background_model") or config["trellis"].get("background_model"),
    }
    missing = []
    for label, model in models.items():
        cached = (hub_root / ("models--" + model.replace("/", "--"))).is_dir()
        print(f"{'CACHED ' if cached else 'MISSING'} {label}: {model}")
        if not cached:
            missing.append(model)
    print("DINOv3 (trellis encoder) is gated: accept its terms on Hugging Face, "
          "then run `hf auth login`. It is downloaded on first TRELLIS use.")
    if not download:
        return 1 if missing else 0
    hf = shutil.which("hf") or str(resolve_runtime(".venv-image/bin/hf"))
    if not Path(hf).is_file() and not shutil.which(hf):
        raise RuntimeError("No `hf` CLI found; run `asset-gen setup` first, then retry --download")
    for model in missing:
        print(f"Downloading {model} ...", flush=True)
        subprocess.run([hf, "download", model], check=True)
    return 0


def show_status(config, catalog, asset_id, as_json=False):
    asset = next((a for a in catalog["assets"] if a["id"] == asset_id), None)
    if asset is None:
        raise ValueError(f"Unknown asset id: {asset_id}")
    job = make_job(config, catalog, asset)
    rows = [{"stage": stage, "done": reusable(job, stage),
             "outputs": [str(p) for p in outputs_for(job, stage)]} for stage in stages_for(asset, "all")]
    if as_json:
        print(json.dumps({"id": asset_id, "kind": asset["kind"], "stages": rows}, indent=2))
    else:
        for row in rows:
            print(f"{'DONE   ' if row['done'] else 'PENDING'} {asset_id}: {row['stage']}")
    return 0


INIT_CONFIG = """{
  "catalog": "assets",
  "output_dir": "output/assets"
}
"""

INIT_EXAMPLE = """{
  // id: unique name, lowercase letters/digits/underscores, must start with
  // a letter. Must match the file name (example_prop.json). Becomes the
  // output folder name.
  "id": "example_prop",

  // kind: which pipeline branch runs.
  //   "mesh"     -> FLUX -> TRELLIS -> Blender -> pack (3D model + animation)
  //   "image"    -> reference image only (portraits, skies, textures)
  //   "particle" -> reference -> cutout -> preset (smoke, fire, explosions)
  "kind": "mesh",

  // category: a label for grouping (aircraft, scenery, prop, effect...).
  // Today it also drives clips (aircraft get all 5, others get turntable)
  // and grounding (scenery sits on the ground).
  "category": "scenery",

  // seed: integer. Same seed + same prompt = same image. Change it to
  // get a different variation of the same asset.
  "seed": 42,

  // size_m: REQUIRED for mesh only. Real-world size in meters (largest
  // dimension). Blender scales the mesh to exactly this. Remove for
  // image/particle assets.
  "size_m": 2.0,

  // rotation_deg: optional [x, y, z] orientation fix applied in Blender,
  // since the reconstruction does not know which way is up. Default [0, 0, 0].
  "rotation_deg": [0, 0, 0],

  // width / height: optional reference image size. Multiples of 16, >= 256.
  // Default 1024x1024. Backgrounds often use 2048x1024. Relevant for
  // image/particle assets; mesh references use the same defaults.
  // "width": 1024,
  // "height": 1024,

  // lod_triangles: optional. Per-asset LOD budgets (positive integers,
  // descending). Overrides the global budgets in pipeline.json.
  // "lod_triangles": [12000, 6000, 2500],

  // particle: REQUIRED for kind "particle" only. "preset" is mandatory
  // (smoke, fire, explosion, contrail); every other field overrides the
  // preset defaults in pipeline.json (amount, lifetime, velocity, gravity,
  // scale_curve, opacity_curve, blending, ...).
  // "particle": { "preset": "smoke" },

  // style_reference: optional path to an approved PNG used as a style
  // guide for FLUX. The file must exist.
  // "style_reference": "/path/to/approved.png",

  // prompt: REQUIRED. This is the COMPLETE prompt, used verbatim. Write
  // everything in one string: the visual style, what the asset is, and
  // framing rules (single isolated object, plain white background, no
  // ground/shadow, no other objects) plus any asset-specific requirements
  // (e.g. symmetric wings, retracted landing gear for aircraft).
  "prompt": "Realistic game asset, physically plausible proportions, restrained surface detail, PBR materials, consistent neutral daylight, no text, no logos. A single weathered granite boulder, isolated on a plain white background. Single isolated object, three-quarter view from slightly above, entire object visible with generous margin, plain white background, even diffuse studio lighting, no ground plane, no cast shadow, no diorama, no other objects, no motion blur. Show exactly one view, never a reference sheet."
}
"""


def init_project(path=".", force=False):
    """Scaffold a minimal project: asset-gen.json + a commented example asset."""
    root = Path(path).expanduser()
    if not root.is_absolute():
        root = Path.cwd() / root
    files = {
        root / "asset-gen.json": INIT_CONFIG,
        root / "assets" / "example_prop.json": INIT_EXAMPLE,
    }
    existing = [str(p) for p in files if p.exists()]
    if existing and not force:
        raise RuntimeError(f"Refusing to overwrite existing files: {', '.join(existing)} "
                           "(use --force to overwrite)")
    for target, content in files.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        print(f"Created {target}")
    print("Next: edit assets/example_prop.json, then run:")
    print("  asset-gen list")
    print("  asset-gen run --asset example_prop --dry-run")
    return 0


def deep_merge(base, override):
    """Recursively merge override into base; scalars and lists replace."""
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def discover_project_config():
    """Nearest asset-gen.json walking up from the current directory, or None."""
    for directory in (Path.cwd(), *Path.cwd().parents):
        candidate = directory / "asset-gen.json"
        if candidate.is_file():
            return candidate
    return None


def load_config(config_path=None):
    """Merge config layers: package defaults, then global
    (~/.config/asset-gen/config.json), then the project file.

    With no explicit path, the project file is discovered by walking up
    from the current directory. Returns (config, catalog_path); the catalog
    path is resolved relative to whichever layer last set it.
    """
    config = read_json(ROOT / "pipeline.json")
    catalog_source = ROOT
    global_path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "asset-gen" / "config.json"
    project_path = config_path or discover_project_config()
    layers = [(global_path, global_path.is_file()), (project_path, project_path is not None)]
    for path, present in layers:
        if not present:
            continue
        layer = read_json(path)
        if "catalog" in layer:
            catalog_source = path.parent
        config = deep_merge(config, layer)
    return config, resolve(config["catalog"], catalog_source)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None,
                        help="project config file (default: nearest asset-gen.json walking up from cwd)")
    sub = parser.add_subparsers(dest="command", required=True)
    health = sub.add_parser("doctor")
    health.add_argument("--deep", action="store_true", help="exercise FlashAttention, mesh and raster CUDA operations")
    sub.add_parser("list")
    for name in ("run", "export-godot"):
        command = sub.add_parser(name)
        command.add_argument("--asset", default="player_jet", help="asset id, comma-separated ids, or all")
        if name == "run":
            command.add_argument("--stage", choices=(*STAGES, "all"), default="all")
            command.add_argument("--force", action="store_true")
            command.add_argument("--dry-run", action="store_true")
            command.add_argument("--reference", type=Path, help="import an approved PNG instead of running FLUX")
            command.add_argument("--mesh-file", type=Path, help="import a GLB instead of running TRELLIS")
        else:
            command.add_argument("--project", default="godot-preview")
    smoke = sub.add_parser("smoke", help="test Blender/packing with procedural test geometry, no AI weights")
    smoke.add_argument("--output", default="output/smoke")
    init = sub.add_parser("init", help="scaffold a minimal project (config + example asset)")
    init.add_argument("--path", default=".", help="project directory (default: current directory)")
    init.add_argument("--force", action="store_true", help="overwrite existing files")
    setup = sub.add_parser("setup", help="create venvs and vendor/ under the tool home")
    setup.add_argument("--component", choices=("all", "tools", "image", "cuda", "trellis", "articulate", "rig"), default="all")
    setup.add_argument("--home", type=Path, help="tool home (default: ASSET_GEN_HOME or ~/.local/share/asset-gen)")
    models = sub.add_parser("models", help="report cached model weights; --download prefetches them")
    models.add_argument("--download", action="store_true")
    status = sub.add_parser("status", help="show which stages are done for an asset")
    status.add_argument("--asset", default="player_jet")
    status.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "init":
        return init_project(args.path, args.force)
    if args.command == "setup":
        return run_setup(args.component, args.home)
    config_path = None
    if args.config:
        config_path = Path(args.config).expanduser()
        if not config_path.is_absolute():
            config_path = Path.cwd() / config_path
    config, catalog_path = load_config(config_path)
    catalog = load_catalog(catalog_path)
    validate(config, catalog)
    if args.command == "models":
        return model_status(config, args.download)
    if args.command == "status":
        return show_status(config, catalog, args.asset, args.json)
    if args.command == "doctor":
        return doctor(config, args.deep)
    if args.command == "list":
        for asset in catalog["assets"]:
            print(f"{asset['id']:24} {asset['kind']:6} {asset['category']}")
        return 0
    if args.command == "smoke":
        config["blender"] = dict(config["blender"], frame_size=128, frames=6, samples=4,
                                  lod_triangles=[400, 250, 100], clips=["idle", "bank_left", "turntable"])
        asset = dict(catalog["assets"][0], id="smoke_plane")
        job = make_job(config, catalog, asset, resolve_output(args.output))
        job["demo"] = True
        # No inference is simulated: the Blender worker creates explicit test geometry.
        directory = Path(job["asset_dir"])
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "job.json", job)
        command = command_for(config, directory / "job.json", "blender")
        subprocess.run(command, check=True, cwd=ROOT)
        execute(config, job, "pack", force=True)
        export_godot(dict(config, output_dir=str(resolve_output(args.output))), [asset], "godot-preview")
        print(f"Smoke outputs: {directory}")
        return 0
    requested = set(args.asset.split(","))
    assets = [a for a in catalog["assets"] if args.asset == "all" or a["id"] in requested]
    if not assets or args.asset != "all" and {a["id"] for a in assets} != requested:
        raise ValueError("Unknown asset id; use `asset-gen list`")
    if args.command == "export-godot":
        export_godot(config, assets, args.project)
        return 0
    if (args.reference or args.mesh_file) and len(assets) != 1:
        raise ValueError("Input overrides require exactly one asset")
    for option, extension in ((args.reference, ".png"), (args.mesh_file, ".glb")):
        if option and (not option.is_file() or option.suffix.lower() != extension):
            raise ValueError(f"Input must be an existing {extension} file: {option}")
    for asset in assets:
        job = make_job(config, catalog, asset)
        for stage in stages_for(asset, args.stage):
            source = args.reference if stage == "reference" else args.mesh_file if stage == "mesh" else None
            execute(config, job, stage, args.force, args.dry_run, source)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
