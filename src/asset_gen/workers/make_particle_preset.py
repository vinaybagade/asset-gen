"""Build particle.json from a job's merged particle config (stdlib only).

The preset is the contract between the pipeline and the Godot-side
particle builder (godot-preview/effects/particle_effect.gd): curves are
[t, value] pairs spanning t=0..1, mapped to GradientTexture1D / CurveTexture
at build time.
"""
import argparse
import json
from pathlib import Path


REQUIRED = ("preset", "amount", "lifetime", "one_shot", "explosiveness", "blending",
            "emission_shape", "emission_radius", "direction", "spread", "velocity",
            "gravity", "damping", "quad_size", "scale_curve", "opacity_curve", "angle_range")


def build_preset(job):
    cfg = job.get("particle") or {}
    missing = [key for key in REQUIRED if key not in cfg]
    if missing:
        raise ValueError(f"Particle config is missing: {', '.join(missing)}")
    if not isinstance(cfg["amount"], int) or cfg["amount"] <= 0:
        raise ValueError("particle.amount must be a positive integer")
    if cfg["lifetime"] <= 0:
        raise ValueError("particle.lifetime must be positive")
    if cfg["blending"] not in {"alpha", "additive"}:
        raise ValueError("particle.blending must be 'alpha' or 'additive'")
    for key in ("scale_curve", "opacity_curve"):
        curve = cfg[key]
        if len(curve) < 2 or curve[0][0] != 0 or curve[-1][0] != 1:
            raise ValueError(f"particle.{key} must span t=0 to t=1")
    return {
        "id": job["asset"]["id"],
        "texture": "texture.png",
        "preset": cfg["preset"],
        "amount": cfg["amount"],
        "lifetime": cfg["lifetime"],
        "one_shot": bool(cfg["one_shot"]),
        "explosiveness": cfg["explosiveness"],
        "blending": cfg["blending"],
        "emission_shape": cfg["emission_shape"],
        "emission_radius": cfg["emission_radius"],
        "direction": cfg["direction"],
        "spread": cfg["spread"],
        "velocity": cfg["velocity"],
        "gravity": cfg["gravity"],
        "damping": cfg["damping"],
        "quad_size": cfg["quad_size"],
        "scale_curve": cfg["scale_curve"],
        "opacity_curve": cfg["opacity_curve"],
        "angle_range": cfg["angle_range"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, required=True)
    args = parser.parse_args()
    job = json.loads(args.job.read_text())
    output = Path(job["asset_dir"]) / "particle.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(build_preset(job), indent=2) + "\n")
    temporary.replace(output)


if __name__ == "__main__":
    main()
