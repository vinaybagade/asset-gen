---
name: asset-gen
description: Generate game assets with the asset-gen CLI (FLUX reference images, TRELLIS.2 3D meshes, Blender LODs/animations/renders, particle effects, Godot export). Use when asked to create, regenerate, or export game assets, 3D models, textures, smoke/fire effects, or to set up the pipeline.
---

# asset-gen

`asset-gen` is a local, GPU pipeline: text prompt → FLUX reference image →
TRELLIS.2 textured mesh → Blender LODs, whole-object animation clips, and
rendered frames. Particle effects (smoke, fire, explosions, contrails) take a
separate branch: `reference → cutout → preset`, producing an RGBA
`texture.png` and a `particle.json` for Godot. Tool state (venvs, `vendor/`)
lives under the tool home (`ASSET_GEN_HOME`, default
`~/.local/share/asset-gen`), never inside a game project.

## Preflight (always, in order)

0. If `asset-gen` is not found: `uv tool install git+https://github.com/vinaybagade/asset-gen`.
1. `asset-gen doctor` — if runtimes are missing, run `asset-gen setup`
   (components: tools, image, cuda, trellis). Do not hand-roll venv setup.
2. `asset-gen models` — if weights are missing, `asset-gen models --download`
   for FLUX/TRELLIS/BiRefNet. DINOv3 is gated: if TRELLIS fails on the encoder,
   stop and tell the user to accept the terms on Hugging Face and run
   `hf auth login` themselves. Never store or invent tokens.
3. Check GPU availability (`nvidia-smi`) before any FLUX/TRELLIS stage. If the
   GPU is busy (e.g. another model server), do not kill processes — run
   CPU-safe stages only (particle `cutout` with `CUDA_VISIBLE_DEVICES=`), or
   wait and retry. Never run FLUX and TRELLIS concurrently.

## Workflow

1. `asset-gen list` — find the asset id. Kinds: `mesh` (full pipeline),
   `image` (reference only), `particle` (reference → cutout → preset).
2. `asset-gen run --asset <id> --dry-run` — preview stages and commands.
3. Run one stage at a time (`--stage reference|mesh|blender|pack|cutout|preset`),
   checking `output/assets/<id>/logs/<stage>.log` between stages. Completed
   stages are fingerprint-cached and reused; do not use `--force` without
   asking the user — it recomputes and can re-download.
4. Verify: `asset-gen status --asset <id>` (all DONE), expected outputs exist
   (`model.glb`, `mesh_report.json`, or `texture.png` + `particle.json`).
5. `asset-gen export-godot --asset <id> [--project <path>]` to copy into a
   Godot project. `--project` defaults to `./godot-preview` relative to the
   current directory (created if missing) — run it from the project folder,
   or pass an absolute path for another project. Particle assets are built
   in Godot via `ParticleEffect.from_preset("res://generated/<id>/particle.json")`.

Inputs: `--reference <png>` skips FLUX (particle assets then cut out the
supplied PNG); `--mesh-file <glb>` skips TRELLIS for mesh assets. Both
require exactly one asset.

## Projects and adding assets

New project: run `asset-gen init` in the project folder (or
`asset-gen init --path <dir>`) — it scaffolds a minimal `asset-gen.json`
plus a commented `assets/example_prop.json` template; it refuses to
overwrite existing files without `--force`.
Config layers deep-merge (package defaults, then `~/.config/asset-gen/config.json`,
then the project's `asset-gen.json` found by walking up from cwd; `--config`
points at an explicit file). Asset files may use `//` and `/* */` comments.

Add one JSON file per asset under the catalog directory: `id` must be lowercase
`[a-z][a-z0-9_]*` and match the file name; `kind` is `mesh` (needs `size_m` > 0),
`image`, or `particle` (needs a `particle` block with a `preset`: smoke, fire,
explosion, or contrail). Mesh assets may set `"animation"` to
`"articulated"` (Particulate parts/joints; needs `asset-gen setup --component
articulate`) or `"rigged"` (UniRig skeleton + skinning; needs `--component
rig`); default is whole-object. Each `prompt` is fully self-contained —
style, framing, and asset-specific rules all live in that file. Validate
with `asset-gen list` (it validates on load) before generating.

## Guardrails

- Ask before: `--force`, `--asset all`, editing the catalog, deleting outputs.
- Never edit `output/` artifacts by hand; regenerate via stages.
- If a stage fails, read the tail of its log first — the CLI already prints it.
  Common fixes: GPU OOM → wait/retry, never kill other processes; HF 429 →
  wait and retry (cached runs use `HF_HUB_OFFLINE` automatically); missing
  venv → `asset-gen setup --component <name>`.
