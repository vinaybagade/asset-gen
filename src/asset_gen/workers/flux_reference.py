"""Local FLUX reference generation; runs in its own Python environment."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, required=True)
    args = parser.parse_args()
    job = json.loads(args.job.read_text())
    import torch
    from diffusers import Flux2KleinPipeline
    from PIL import Image

    if not torch.cuda.is_available():
        raise RuntimeError("FLUX generation requires a CUDA GPU")
    settings = job["image"]
    offload = settings.get("cpu_offload", True)
    pipe = Flux2KleinPipeline.from_pretrained(
        settings["model"], dtype=torch.bfloat16,
        device_map=None if offload else "cuda", low_cpu_mem_usage=True,
    )
    if offload:
        pipe.enable_model_cpu_offload()
    kwargs = {}
    # An optional approved design/style image improves cross-asset consistency.
    if job["asset"].get("style_reference"):
        with Image.open(job["asset"]["style_reference"]) as source:
            kwargs["image"] = source.convert("RGB")
    image = pipe(
        prompt=job["prompt"],
        width=settings["width"],
        height=settings["height"],
        num_inference_steps=settings["steps"],
        guidance_scale=1.0,
        generator=torch.Generator(device="cuda").manual_seed(job["asset"]["seed"]),
        **kwargs,
    ).images[0]
    image.save(Path(job["asset_dir"]) / "reference.png")


if __name__ == "__main__":
    main()
