"""Official TRELLIS.2 image -> PBR GLB interface, isolated from FLUX."""
import argparse
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")


def prepare_config(source, model, background):
    """Use an explicitly selected remover, preserving remote checkpoint locations.

    Upstream's default pipeline.json selects briaai/RMBG-2.0. We instead use
    ZhengPeng7/BiRefNet (MIT) through the same upstream BiRefNet interface.
    """
    config = json.loads(json.dumps(source))
    for key, value in config["args"]["models"].items():
        if value.startswith("ckpts/"):
            config["args"]["models"][key] = f"{model.rstrip('/')}/{value}"
    config["args"]["rembg_model"] = {"name": "BiRefNet", "args": {"model_name": background}}
    return config


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", required=True, type=Path)
    args = parser.parse_args()
    job = json.loads(args.job.read_text())
    repo = Path(job["trellis_repo"])
    sys.path.insert(0, str(repo))
    # Some upstream assets are resolved relative to the repository.
    os.chdir(repo)
    import torch
    from PIL import Image
    from trellis2.pipelines import Trellis2ImageTo3DPipeline
    from trellis2 import models as trellis_models
    import o_voxel
    from huggingface_hub import hf_hub_download, hf_hub_url, get_hf_file_metadata

    if not torch.cuda.is_available():
        raise RuntimeError("TRELLIS requires CUDA")
    settings = job["trellis"]
    output = Path(job["asset_dir"])
    model = settings["model"]
    original_config = Path(model) / "pipeline.json"
    if not original_config.is_file():
        original_config = Path(hf_hub_download(model, "pipeline.json"))
    config = prepare_config(json.loads(original_config.read_text()), model, settings["background_model"])
    # Check account access before loading the large reconstruction checkpoints.
    encoder = config["args"]["image_cond_model"]["args"]["model_name"]
    if not Path(encoder).is_dir():
        try:
            get_hf_file_metadata(hf_hub_url(encoder, "model.safetensors"))
        except Exception as error:
            raise RuntimeError(f"Cannot access TRELLIS image encoder {encoder}. "
                               "Accept its access terms on Hugging Face, then run hf auth login "
                               "locally. See README.md.") from error
    config_directory = output / "trellis_config"
    config_directory.mkdir(exist_ok=True)
    (config_directory / "pipeline.json").write_text(json.dumps(config, indent=2) + "\n")
    original_loader = trellis_models.from_pretrained

    def load_on_device(path, **kwargs):
        # Upstream otherwise constructs every model in system RAM first. A 48 GB
        # GPU can hold the weights while this host has only 16 GB system RAM.
        with torch.device(settings.get("load_device", "cpu")):
            return original_loader(path, **kwargs)

    with patch.object(trellis_models, "from_pretrained", load_on_device):
        pipeline = Trellis2ImageTo3DPipeline.from_pretrained(str(config_directory))
    pipeline.low_vram = settings["low_vram"]
    pipeline.cuda()
    with Image.open(output / "reference.png") as source:
        image = source.copy()
    mesh = pipeline.run(
        image,
        seed=job["asset"]["seed"],
        pipeline_type=settings["pipeline_type"],
        preprocess_image=True,
    )[0]
    mesh.simplify(16777216)  # Upstream nvdiffrast index limit.
    glb = o_voxel.postprocess.to_glb(
        vertices=mesh.vertices,
        faces=mesh.faces,
        attr_volume=mesh.attrs,
        coords=mesh.coords,
        attr_layout=mesh.layout,
        voxel_size=mesh.voxel_size,
        aabb=[[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]],
        decimation_target=settings["decimation_target"],
        texture_size=settings["texture_size"],
        remesh=settings["remesh"],
        verbose=True,
    )
    # Standard PNG/JPEG textures: no EXT_texture_webp dependency in Godot.
    glb.export(str(output / "raw.glb"))


if __name__ == "__main__":
    main()
