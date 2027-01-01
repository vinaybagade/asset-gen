# Game Asset Pipeline

A local pipeline for creating game assets from text descriptions, reference
images, or existing 3D models. It produces textured models, basic animations,
and rendered frames, with a Godot project for previewing the results.

The starter catalog uses aircraft and scenery. Add your own entries to generate
other assets.

## Pipeline

**Text description → 2D reference image → textured 3D model → animation and renders**

Particle effects instead take the branch
**text description → reference image → transparent cutout → particle preset**.

- **FLUX** generates the reference image.
- **TRELLIS.2** reconstructs a textured mesh.
- **Blender** prepares lower-detail models, animates them, and renders frames.

Image-only assets, such as portraits or background plates, finish at the
reference-image stage.

Particle effects, such as smoke or fire, take a separate branch:
`reference → cutout → preset`. BiRefNet removes the white background to
produce an RGBA `texture.png`, and a `particle.json` preset describes how
Godot should animate many copies of it at runtime. They never go through
TRELLIS or Blender. The cutout stage runs in the TRELLIS environment (which
already carries BiRefNet's dependencies); it falls back to CPU when no CUDA
device is visible, e.g. `CUDA_VISIBLE_DEVICES= python3 pipeline.py run
--asset effect_smoke --stage cutout`.

## Input

Each run selects an asset from [catalog.json](catalog.json). An entry describes
what to generate and supplies its ID, category, seed, size, and orientation.

For example, add this object to the catalog's `assets` array:

```json
{
  "id": "example_prop",
  "kind": "mesh",
  "category": "scenery",
  "prompt": "A single weathered granite boulder, isolated on a plain white background.",
  "seed": 42,
  "size_m": 2.0,
  "rotation_deg": [0, 0, 0]
}
```

You can start from any of these inputs:

| Input | Where the pipeline starts |
| --- | --- |
| Catalog text prompt | FLUX generates a reference image |
| Approved PNG with `--reference` | TRELLIS reconstructs the supplied image (particle assets: cutout runs on the supplied PNG) |
| Existing GLB with `--mesh-file` | Blender prepares and renders the supplied model |

The catalog entry still provides the naming and export settings when you supply
a PNG or GLB. Use `kind: "image"` for assets that only need an image, and
`kind: "particle"` (with a `particle` preset block) for particle effects.

## Output

Generated files are saved under `output/assets/<asset_id>/`:

```text
reference.png             2D reference
raw.glb                   Textured reconstruction
model.glb                 Main optimized model
lod_1.glb, lod_2.glb       Lower-detail models
master.blend              Editable Blender source
animations/<clip>.glb     Models with animation clips
frames/<clip>/*.png       Transparent animation frames
sheets/<clip>.png         Sprite sheets
sheets/<clip>.json        Frame positions and timing
mesh_report.json          Geometry and animation details
texture.png               Transparent particle cutout (particle assets)
particle.json             Particle preset for Godot (particle assets)
logs/                     Stage logs
```

Prompts, run settings, and completion metadata are also saved with each asset.
Image-only entries produce the reference image and run metadata. Particle
entries produce `texture.png` (transparent cutout) and `particle.json`
(preset for `godot-preview/effects/particle_effect.gd`).

A [sample turntable GIF](output/previews/player_jet_turntable.gif) was created from
the generated jet's renders. Automatic GIF export is not yet implemented.

## How to run

Run commands from the project root after completing setup.

```bash
# Check the installation and CUDA operations.
python3 pipeline.py doctor --deep

# List available assets.
python3 pipeline.py list

# Generate an asset from the catalog.
python3 pipeline.py run --asset player_jet
```

Replace `player_jet` with your asset ID, such as `example_prop` after adding it
to the catalog.

Useful options:

- `--asset id1,id2` selects multiple assets; `--asset all` selects the catalog.
- `--dry-run` previews the stages and commands.
- `--stage reference`, `mesh`, `blender`, or `pack` runs one stage
  (`cutout` and `preset` for particle assets).
- `--force` reruns the selected stages.

Completed, unchanged stages are reused automatically.

### Generate a particle effect

```bash
python3 pipeline.py run --asset effect_smoke
python3 pipeline.py export-godot --asset effect_smoke
```

This produces `texture.png` and `particle.json`; build a live emitter in
Godot with `ParticleEffect.from_preset("res://generated/effect_smoke/particle.json")`.
The cutout + preset + export chain for `effect_smoke` is verified; Godot
playback of the generated preset is not yet verified.

### Use a reference image

```bash
python3 pipeline.py run --asset player_jet --reference /path/to/reference.png
```

### Use an existing 3D model

Import the GLB, then run the Blender and packing stages:

```bash
python3 pipeline.py run --asset player_jet --stage mesh --mesh-file /path/to/model.glb
python3 pipeline.py run --asset player_jet --stage blender
python3 pipeline.py run --asset player_jet --stage pack
```

### Preview in Godot

```bash
python3 pipeline.py export-godot --asset player_jet
```

Open `godot-preview/project.godot`. Arrow keys select an asset, Space cycles
animations, and R toggles camera orbit.

To copy built assets into your own Godot project:

```bash
python3 pipeline.py export-godot --asset player_jet --project /path/to/godot-project
```

For a 3D game, use the GLB models. Rendered frames and sprite sheets are useful
for menus, previews, and sprite-based effects.

## Setup

You need Linux, Python 3.12, [uv](https://docs.astral.sh/uv/getting-started/installation/),
Git, C++ build tools, an NVIDIA GPU with a compatible driver, and Blender.
Godot is required for the included preview and full integration test.

The verified setup uses an RTX 6000 Ada with 48 GB VRAM, 16 GB system RAM,
Blender 5.3.1, and Godot 4.5.1. Current native builds target Ada compute capability
8.9; other hardware may need build or memory-setting changes.

```bash
python3 scripts/setup.py --component tools
python3 scripts/setup.py --component image
python3 scripts/install_cuda.py
python3 scripts/setup.py --component trellis
```

These commands create isolated Python environments and install CUDA build tools
under `vendor/`. They do not change the NVIDIA driver.

TRELLIS uses the gated [DINOv3 model](https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m).
Request access through your Hugging Face account, then sign in locally:

```bash
.venv-image/bin/hf auth login
```

Model weights download on first use and are cached. Inference runs locally.

Set the Blender executable in `pipeline.json` if it is not on your `PATH`.
The full test uses the bundled Godot binary when available; otherwise set:

```bash
export GODOT_BIN=/absolute/path/to/godot
```

## Configuration

- [catalog.json](catalog.json): asset descriptions and shared visual style.
- [pipeline.json](pipeline.json): models, runtime paths, mesh budgets, rendering,
  and particle preset defaults (per-asset `particle` blocks override them).

`size_m` sets the largest bounding-box dimension in meters. Use `rotation_deg`
to correct an asset's orientation. Review the model before exporting it to a game.

Aircraft currently receive idle, banking, pitching, and turntable clips.
Other meshes receive a turntable. These are whole-object animations; moving
parts require separate geometry and rigging.

## Testing

Run the real-model test, including artifact checks and Godot playback:

```bash
python3 scripts/test_pipeline.py --asset player_jet
```

Add `--quick` for a smaller reconstruction and fewer rendered frames.
Successful runs print `REAL_PIPELINE_TEST_PASSED`; reports are saved in
`output/test-runs/`. See [VALIDATION.md](VALIDATION.md) for the verified results.

For unit checks and a procedural smoke test that does not run the AI models:

```bash
.venv-tools/bin/python -m unittest discover -s tests -v
python3 pipeline.py smoke
```

The unit suite covers the particle stages (routing, preset defaults,
fingerprint invalidation, cutout alpha helpers, and particle export). The
`effect_smoke` cutout + preset + export chain was verified on 2026-12-31
with the cutout running on CPU; Godot playback of the preset is still to be
verified in the editor.

## Roadmap

Next stage: aircraft variants, portraits, scenery, sky and terrain assets,
combat effects, HUD artwork, and audio. Also planned: automatic GIF previews
and visual approval of generated assets.

The current pipeline covers image generation, mesh reconstruction, basic
animation, particle-effect presets, and exports. Multi-variant particle
textures, particle preview in Godot, art cleanup, articulated rigging,
interface assembly, and audio production remain next-stage work.

## Models and licenses

The pipeline uses [FLUX.2 Klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B)
(Apache 2.0), [TRELLIS.2](https://github.com/microsoft/TRELLIS.2) (MIT model/code),
[BiRefNet](https://huggingface.co/ZhengPeng7/BiRefNet) (MIT background removal),
and [DINOv3](https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m)
(its own license and access terms). Native dependencies retain their own terms.
