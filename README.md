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
device is visible, e.g. `CUDA_VISIBLE_DEVICES= asset-gen run
--asset effect_smoke --stage cutout`.

## Input

Each run selects an asset from the catalog directory: one `<id>.json` file per
asset, each with a fully self-contained prompt (style, framing rules, and any
asset-specific requirements are all written into that file's `prompt` — nothing
is shared between assets). Asset files may use `//` and `/* */` comments.

Start a new project with `asset-gen init`, which scaffolds a minimal
`asset-gen.json` and a commented `assets/example_prop.json` template. To add an
asset by hand, copy that template, rename it to `<id>.json`, and fill in the
fields (see the comments in the file).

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

## Install

Install the `asset-gen` command from GitHub (requires [uv](https://docs.astral.sh/uv/getting-started/installation/)):

```bash
uv tool install git+https://github.com/vinaybagade/asset-gen
```

Then create the runtime environments and check the installation:

```bash
asset-gen setup          # venvs + CUDA + TRELLIS.2, under ~/.local/share/asset-gen
asset-gen models         # report which model weights are cached
asset-gen doctor --deep  # check runtimes and CUDA operations
```

Tool state (venvs, `vendor/`, lockfiles) lives under the tool home
(`ASSET_GEN_HOME`, default `~/.local/share/asset-gen`), never inside a game
project. Output defaults to `./output/assets` relative to your current
directory. A project `asset-gen.json` is discovered by walking up from the current directory; `--config` points at an explicit file instead. The root
`pipeline.py` remains as a backwards-compatible shim for checkouts.

## How to run

Scaffold a project first (creates `asset-gen.json` and a commented
`assets/example_prop.json` template in the current directory):

```bash
asset-gen init
```

Then:

```bash
# Check the installation and CUDA operations.
asset-gen doctor --deep

# List available assets.
asset-gen list

# Generate an asset from the catalog.
asset-gen run --asset player_jet

# Check which stages are done for an asset.
asset-gen status --asset player_jet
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
asset-gen run --asset effect_smoke
asset-gen export-godot --asset effect_smoke
```

This produces `texture.png` and `particle.json`; build a live emitter in
Godot with `ParticleEffect.from_preset("res://generated/effect_smoke/particle.json")`.
The cutout + preset + export chain for `effect_smoke` is verified; Godot
playback of the generated preset is not yet verified.

### Use a reference image

```bash
asset-gen run --asset player_jet --reference /path/to/reference.png
```

### Use an existing 3D model

Import the GLB, then run the Blender and packing stages:

```bash
asset-gen run --asset player_jet --stage mesh --mesh-file /path/to/model.glb
asset-gen run --asset player_jet --stage blender
asset-gen run --asset player_jet --stage pack
```

### Preview in Godot

```bash
asset-gen export-godot --asset player_jet
```

Open `godot-preview/project.godot`. Arrow keys select an asset, Space cycles
animations, and R toggles camera orbit.

To copy built assets into your own Godot project:

```bash
asset-gen export-godot --asset player_jet --project /path/to/godot-project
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
asset-gen setup           # tools + image + CUDA + trellis, in order
asset-gen setup --component trellis   # just one component (tools|image|cuda|trellis)
```

This creates isolated Python environments and installs CUDA build tools under
the tool home (`~/.local/share/asset-gen`, override with `ASSET_GEN_HOME`).
It does not change the NVIDIA driver. Use `asset-gen models --download` to
prefetch FLUX, TRELLIS.2, and BiRefNet weights instead of downloading them on
first use.

TRELLIS uses the gated [DINOv3 model](https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m).
Request access through your Hugging Face account, then sign in locally:

```bash
~/.local/share/asset-gen/.venv-image/bin/hf auth login
```

Model weights download on first use and are cached. Inference runs locally.

Set the Blender executable in a project or global config if it is not on your `PATH`.
The full test uses the bundled Godot binary when available; otherwise set:

```bash
export GODOT_BIN=/absolute/path/to/godot
```

## Configuration

- `src/asset_gen/pipeline.json`: package defaults — models, runtime paths,
  mesh budgets, rendering, and particle preset defaults. Never edited by users.
- `~/.config/asset-gen/config.json`: optional global overrides (Blender path, etc.).
- `asset-gen.json` in a project: a partial override (usually just `catalog` and
  `output_dir`), found by walking up from the current directory; `--config` picks
  an explicit file instead. Layers deep-merge in the order above, and a `catalog`
  path is resolved relative to the file that set it.
- `assets/`: one JSON file per asset, each with a fully self-contained prompt.

`size_m` sets the largest bounding-box dimension in meters. Use `rotation_deg`
to correct an asset's orientation. Review the model before exporting it to a game.

Aircraft currently receive idle, banking, pitching, and turntable clips.
Other meshes receive a turntable. These are whole-object animations.

Mesh assets can opt into part-level animation with `"animation"`:
`"articulated"` runs Particulate (parts + joints) after TRELLIS and animates
each part within its joint range in Blender; `"rigged"` runs UniRig
(skeleton + skinning) and exports a skinned `model.glb` (no motion clips
yet). Setup: `asset-gen setup --component articulate` / `--component rig`.

## Testing

Run the real-model test, including artifact checks and Godot playback:

```bash
PYTHONPATH=src python3 -m asset_gen.scripts.test_pipeline --asset player_jet  # checkout dev tool
```

Add `--quick` for a smaller reconstruction and fewer rendered frames.
Successful runs print `REAL_PIPELINE_TEST_PASSED`; reports are saved in
`output/test-runs/`. See [VALIDATION.md](VALIDATION.md) for the verified results.

For unit checks and a procedural smoke test that does not run the AI models:

```bash
~/.local/share/asset-gen/.venv-tools/bin/python -m unittest discover -s tests -v
asset-gen smoke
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
