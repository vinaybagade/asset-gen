#!/usr/bin/env python3
"""Create project-local environments without altering system Python or drivers."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

def tool_home():
    """Where venvs and vendor/ live; never inside a game project."""
    return Path(os.environ.get("ASSET_GEN_HOME") or Path.home() / ".local/share/asset-gen")


ROOT = tool_home()  # venvs, vendor/, lockfiles live here, not in the package
TRELLIS_REVISION = "75fbf0183001ed9876c8dbb35de6b68552ee08bd"
DIFFUSERS_REVISION = "e4de37173a69081565cd9f93feb7861351122423"


def run(command, cwd=None, env=None):
    print("+ " + " ".join(map(str, command)), flush=True)
    subprocess.run(list(map(str, command)), cwd=cwd or ROOT, env=env, check=True)


def clone(url, directory, revision=None, env=None):
    if not directory.exists():
        command = ["git", "clone", "--recursive", "--shallow-submodules", "--depth", "1"]
        if revision and not re.fullmatch(r"[0-9a-f]{40}", revision):
            command += ["--branch", revision]
        run([*command, url, directory], env=env)
    if revision:
        present = subprocess.run(["git", "cat-file", "-e", revision + "^{commit}"],
                                 cwd=directory, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if present.returncode:
            run(["git", "fetch", "--depth", "1", "origin", revision], cwd=directory, env=env)
        run(["git", "checkout", "--detach", revision], cwd=directory, env=env)
    run(["git", "submodule", "update", "--init", "--recursive"], cwd=directory, env=env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--component", choices=["tools", "image", "trellis", "articulate", "rig"], required=True)
    parser.add_argument("--home", type=Path, default=None, help="tool home (default: ASSET_GEN_HOME or ~/.local/share/asset-gen)")
    args = parser.parse_args()
    global ROOT
    if args.home:
        ROOT = args.home.resolve()
    uv = shutil.which("uv")
    if not uv:
        raise RuntimeError("Install uv first: https://docs.astral.sh/uv/getting-started/installation/")
    # Fail before downloading Python or packages when native prerequisites are missing.
    environment = os.environ.copy()
    if args.component == "trellis":
        cuda = Path(environment.get("CUDA_HOME", str(ROOT / "vendor/cuda-12.4")))
        nvcc = shutil.which("nvcc") or str(cuda / "bin/nvcc")
        if not Path(nvcc).is_file():
            raise RuntimeError("TRELLIS setup needs the full CUDA Toolkit (recommended 12.4), "
                               "including nvcc. The GPU driver alone is insufficient. "
                               "Install the toolkit, set CUDA_HOME, then rerun this command.")
        environment["CUDA_HOME"] = str(Path(nvcc).resolve().parents[1])
        environment["TORCH_CUDA_ARCH_LIST"] = "8.9"  # RTX 6000 Ada
        environment["MAX_JOBS"] = environment.get("MAX_JOBS", "2")
        environment["PATH"] = str(cuda / "bin") + os.pathsep + environment["PATH"]
        environment["LD_LIBRARY_PATH"] = str(cuda / "lib64") + os.pathsep + environment.get("LD_LIBRARY_PATH", "")
    venv = ROOT / f".venv-{args.component}"
    version = {"trellis": "3.10", "articulate": "3.10", "rig": "3.11"}.get(args.component, "3.12")
    if not venv.exists():
        venv.parent.mkdir(parents=True, exist_ok=True)
        run([uv, "venv", "--seed", "--python", version, venv])
    python = venv / "bin/python"

    def pip(*packages, extra=()):
        run([uv, "pip", "install", "--python", python, *extra, *packages], env=environment)

    if args.component == "tools":
        pip("Pillow>=11,<13")
    elif args.component == "image":
        pip("torch==2.7.1", "torchvision==0.22.1",
            extra=("--index-url", "https://download.pytorch.org/whl/cu128"))
        pip(f"git+https://github.com/huggingface/diffusers.git@{DIFFUSERS_REVISION}",
            "transformers>=4.57,<6", "accelerate>=1.10,<2", "safetensors", "Pillow>=11,<13", "sentencepiece")
    elif args.component == "articulate":
        # Particulate (Python 3.10, torch 2.4 / CUDA 12.4). It bundles
        # PartField feature extraction; the checkpoint downloads on first use.
        vendor = ROOT / "vendor"
        vendor.mkdir(exist_ok=True)
        clone("https://github.com/RuiningLi/particulate.git", vendor / "Particulate")
        pip("torch==2.4.0", "torchvision==0.19.0",
            extra=("--index-url", "https://download.pytorch.org/whl/cu124"))
        if (vendor / "Particulate" / "requirements.txt").is_file():
            run([uv, "pip", "install", "--python", python,
                 "-r", str(vendor / "Particulate" / "requirements.txt")], env=environment)
    elif args.component == "rig":
        # UniRig (Python 3.11, torch >= 2.3.1). flash-attn/spconv need
        # CUDA_HOME set during their builds; use the vendored CUDA 12.4.
        vendor = ROOT / "vendor"
        vendor.mkdir(exist_ok=True)
        cuda = Path(environment.get("CUDA_HOME", str(vendor / "cuda-12.4")))
        if (cuda / "bin/nvcc").is_file():
            environment["CUDA_HOME"] = str(cuda)
            environment["PATH"] = str(cuda / "bin") + os.pathsep + environment["PATH"]
            environment["LD_LIBRARY_PATH"] = str(cuda / "lib64") + os.pathsep + environment.get("LD_LIBRARY_PATH", "")
        clone("https://github.com/VAST-AI-Research/UniRig.git", vendor / "UniRig")
        # Pin to CUDA 12.4 builds: unpinned torch now ships CUDA 13.x,
        # which has no flash-attn wheels for this toolkit.
        pip("torch==2.6.0", "torchvision==0.21.0", "numpy==1.26.4",
            extra=("--index-url", "https://download.pytorch.org/whl/cu124"))
        if (vendor / "UniRig" / "requirements.txt").is_file():
            # flash-attn builds against the already-installed torch.
            run([uv, "pip", "install", "--python", python, "--no-build-isolation",
                 "-r", str(vendor / "UniRig" / "requirements.txt")], env=environment)
    else:
        vendor = ROOT / "vendor"
        vendor.mkdir(exist_ok=True)
        repo = vendor / "TRELLIS.2"
        clone("https://github.com/microsoft/TRELLIS.2.git", repo, TRELLIS_REVISION)
        pip("torch==2.6.0", "torchvision==0.21.0",
            extra=("--index-url", "https://download.pytorch.org/whl/cu124"))
        # PyTorch's pinned NVIDIA wheels supply matching math headers/libraries.
        # Overlay those onto the small compiler/runtime redistributable install.
        site_packages = next((venv / "lib").glob("python*/site-packages"))
        for package in (site_packages / "nvidia").iterdir():
            for folder in ("include", "lib"):
                source = package / folder
                destination = Path(environment["CUDA_HOME"]) / folder
                if source.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                    for path in source.iterdir():
                        target = destination / path.name
                        if not target.exists() and not target.is_symlink():
                            target.symlink_to(path, target_is_directory=path.is_dir())
        # NVIDIA runtime wheels carry versioned SONAMEs but no -dev linker names.
        # Native extensions use e.g. -lnvrtc, which needs libnvrtc.so.
        library_dir = Path(environment["CUDA_HOME"]) / "lib"
        for library in library_dir.glob("*.so.*"):
            alias = library_dir / (library.name.split(".so.")[0] + ".so")
            if not alias.exists() and not alias.is_symlink():
                alias.symlink_to(library.name)
        pip("setuptools", "wheel", "packaging", "ninja", "numpy", "Pillow", "imageio",
            "imageio-ffmpeg", "tqdm", "easydict", "opencv-python-headless", "trimesh",
            "transformers>=4.56,<5", "tensorboard", "pandas", "lpips", "zstandard", "kornia",
            "timm", "einops", "accelerate", "huggingface_hub", "safetensors")
        pip("git+https://github.com/EasternJournalist/utils3d.git@9a4eb15e4021b67b12c460c7057d642626897ec8")
        pip("flash-attn==2.7.3", extra=("--no-build-isolation",))
        # Mirrors upstream inference dependencies, avoiding its sudo/system changes.
        for name, url, revision in [
            ("nvdiffrast", "https://github.com/NVlabs/nvdiffrast.git", "v0.4.0"),
            ("nvdiffrec", "https://github.com/JeffreyXiang/nvdiffrec.git", "renderutils"),
            ("CuMesh", "https://github.com/JeffreyXiang/CuMesh.git", None),
            ("FlexGEMM", "https://github.com/JeffreyXiang/FlexGEMM.git", None),
        ]:
            directory = vendor / name
            clone(url, directory, revision, environment)
            pip(str(directory), extra=("--no-build-isolation",))
        # Its direct Git URL dependencies otherwise rebuild the two packages
        # installed immediately above, despite identical source revisions.
        pip(str(repo / "o-voxel"), extra=("--no-build-isolation", "--no-deps"))
        environment["PYTHONPATH"] = str(repo)
        run([python, "-c", "from trellis2.pipelines import Trellis2ImageTo3DPipeline; import o_voxel; print('TRELLIS imports OK')"],
            cwd=repo, env=environment)
    frozen = subprocess.check_output([uv, "pip", "freeze", "--python", str(python)], text=True)
    (ROOT / f"requirements-{args.component}.lock.txt").write_text(frozen)
    print(f"Ready: {venv}")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print(f"SETUP ERROR: {error}", file=sys.stderr)
        sys.exit(1)
