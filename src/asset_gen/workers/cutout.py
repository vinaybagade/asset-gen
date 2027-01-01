"""Cut a FLUX reference into an RGBA particle texture with BiRefNet.

Runs in the TRELLIS venv, which already carries BiRefNet's dependencies.
The raw reference.png is
left untouched; only texture.png is produced. Pure-PIL helpers are kept
importable without torch so they can be unit-tested.
"""
import argparse
import json
from pathlib import Path


def feather_alpha(alpha, radius=2):
    """Soften a hard matte so soft smoke/fire edges don't look cut out."""
    from PIL import ImageFilter

    return alpha.filter(ImageFilter.GaussianBlur(radius))


def apply_mask(source, mask):
    """Composite an RGB image onto transparent black using an L-mode mask."""
    rgba = source.convert("RGBA")
    rgba.putalpha(feather_alpha(mask))
    return rgba


def alpha_coverage(alpha):
    """Fraction of pixels with alpha > 128."""
    histogram = alpha.histogram()
    return sum(histogram[129:]) / max(1, sum(histogram))


def validate_alpha(alpha):
    coverage = alpha_coverage(alpha)
    if coverage < 0.001 or coverage > 0.95:
        raise RuntimeError(f"Cutout alpha coverage {coverage:.3f} is implausible; "
                           "the matte is empty or the background was not removed")


def predict_mask(model_name, image):
    # Mirrors vendor/TRELLIS.2/trellis2/pipelines/rembg/BiRefNet.py: the Hub
    # repo ships custom remote code and no preprocessor_config.json, so the
    # model is loaded with trust_remote_code and inputs are resized to
    # 1024x1024 and ImageNet-normalized by hand.
    import torch
    from torchvision import transforms
    from transformers import AutoModelForImageSegmentation

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForImageSegmentation.from_pretrained(
        model_name, trust_remote_code=True).to(device)
    model.eval()
    inputs = transforms.Compose([
        transforms.Resize((1024, 1024)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])(image).unsqueeze(0).to(device)
    with torch.no_grad():
        preds = model(inputs)[-1].sigmoid().cpu()
    from PIL import Image

    return transforms.ToPILImage()(preds[0].squeeze()).resize(image.size)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, required=True)
    args = parser.parse_args()
    job = json.loads(args.job.read_text())
    model_name = job.get("background_model")
    if not model_name:
        raise RuntimeError("Job has no background_model for the cutout stage")
    from PIL import Image

    asset_dir = Path(job["asset_dir"])
    with Image.open(asset_dir / "reference.png") as source:
        source = source.convert("RGB")
    mask = predict_mask(model_name, source)
    result = apply_mask(source, mask)
    validate_alpha(result.getchannel("A"))
    result.save(asset_dir / "texture.png")


if __name__ == "__main__":
    main()
