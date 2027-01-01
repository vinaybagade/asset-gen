#!/usr/bin/env python3
"""Install NVIDIA's compiler/runtime redistributables under vendor, no sudo."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tarfile
import tempfile
from urllib.request import urlopen

def tool_home():
    return Path(os.environ.get("ASSET_GEN_HOME") or Path.home() / ".local/share/asset-gen")


ROOT = tool_home()
BASE = "https://developer.download.nvidia.com/compute/cuda/redist/"


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=None)
    args = parser.parse_args()
    root = args.home.resolve() if args.home else ROOT
    prefix = root / "vendor/cuda-12.4"
    cache = root / "vendor/cuda-downloads"
    cache.mkdir(parents=True, exist_ok=True)
    manifest = json.load(urlopen(BASE + "redistrib_12.4.1.json", timeout=30))
    for component in ("cuda_nvcc", "cuda_cudart", "cuda_cccl"):
        item = manifest[component]["linux-x86_64"]
        archive = cache / Path(item["relative_path"]).name
        if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != item["sha256"]:
            print("Downloading", component, item["size"], "bytes", flush=True)
            temporary = archive.with_suffix(".part")
            with urlopen(BASE + item["relative_path"], timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            if hashlib.sha256(temporary.read_bytes()).hexdigest() != item["sha256"]:
                raise RuntimeError("CUDA archive checksum mismatch")
            temporary.replace(archive)
        with tempfile.TemporaryDirectory(dir=cache) as unpack:
            with tarfile.open(archive) as source:
                source.extractall(unpack, filter="data")
            content = next(Path(unpack).iterdir())
            for path in content.iterdir():
                target = prefix / path.name
                if path.is_dir():
                    shutil.copytree(path, target, dirs_exist_ok=True, symlinks=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, target)
            license_path = content / "LICENSE"
            if license_path.exists():
                destination = prefix / "licenses" / component
                destination.mkdir(parents=True, exist_ok=True)
                shutil.copy2(license_path, destination / "LICENSE")
    if (prefix / "lib").exists() and not (prefix / "lib64").exists():
        (prefix / "lib64").symlink_to("lib", target_is_directory=True)
    (prefix / "redistrib.json").write_text(json.dumps(manifest, indent=2))
    print("CUDA_HOME=" + str(prefix))


if __name__ == "__main__":
    main()
