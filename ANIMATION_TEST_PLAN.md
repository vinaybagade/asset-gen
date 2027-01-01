# Animation Test Plan (for Codex / any agent)

This plan verifies the whole `asset-gen` pipeline end to end on a clean
install, including the two new animation tiers:

- **Tier 2 — articulated**: `"animation": "articulated"` → Particulate parts/joints
- **Tier 3 — rigged**: `"animation": "rigged"` → UniRig skeleton + skinning

It also verifies animations visually by encoding rendered frames to MP4.

**Rules for the runner:**

- Never kill GPU processes. If the GPU is busy, stop and report — do not
  terminate anything holding GPU memory.
- Never use `--force` unless a step explicitly says so.
- Run stages one at a time and check `logs/<stage>.log` between stages.
- Record actual outputs (command output, file listings, `ffprobe` results)
  in the report at the end. Do not guess pass/fail — quote evidence.

---

## 0. Prerequisites

- Linux, `uv`, `git`, C++ build tools, Blender on PATH, ffmpeg on PATH.
- NVIDIA GPU with ~48 GB VRAM, **fully free**: `nvidia-smi` must show
  ~0 MiB used. Unload any model server first.
- Hugging Face account with access to the gated DINOv3 model, signed in
  (`hf auth login`).

## 1. Clean install

```bash
uv tool uninstall asset-gen 2>/dev/null || true
rm -rf ~/.local/share/asset-gen .venv-* vendor
rm -rf ~/.cache/huggingface/hub/models--black-forest-labs--FLUX.2-klein-4B \
       ~/.cache/huggingface/hub/models--microsoft--TRELLIS.2-4B \
       ~/.cache/huggingface/hub/models--microsoft--TRELLIS-image-large \
       ~/.cache/huggingface/hub/models--ZhengPeng7--BiRefNet \
       ~/.cache/huggingface/hub/models--facebook--dinov3-vitl16-pretrain-lvd1689m
uv tool install git+https://github.com/vinaybagade/asset-gen
asset-gen setup
asset-gen doctor --deep
asset-gen models --download
asset-gen models
```

**Pass:** `doctor --deep` prints all `OK` and
`TRELLIS_CUDA_CHECK_PASSED`; `models` shows image/trellis/background `CACHED`.

## 2. Test project

```bash
mkdir -p ~/animation-test && cd ~/animation-test
asset-gen init
rm assets/example_prop.json
```

Add the articulated test asset (a radar dish that should rotate):

```bash
cp ~/.local/share/uv/tools/asset-gen/lib/python3.13/site-packages/asset_gen/assets/radar_station.json assets/
python3 -c "
import json; p='assets/radar_station.json'; d=json.load(open(p)); d['animation']='articulated'; json.dump(d, open(p,'w'), indent=2)"
```

Add the rigged test asset (a creature — UniRig is trained on characters/animals):

```bash
cat > assets/test_dragon.json <<'EOF'
{
  "id": "test_dragon", "kind": "mesh", "category": "creature",
  "seed": 3001, "size_m": 6.0, "rotation_deg": [0, 0, 0],
  "animation": "rigged",
  "prompt": "Realistic game asset, physically plausible proportions, restrained surface detail, PBR materials, consistent neutral daylight, no text, no logos. A single small fantasy dragon, full body, standing pose, wings folded, long tail, clean external silhouette. Single isolated object, three-quarter view from slightly above, entire object visible with generous margin, plain white background, even diffuse studio lighting, no ground plane, no cast shadow, no diorama, no other objects, no motion blur. Show exactly one view, never a reference sheet."
}
EOF
asset-gen list
```

**Pass:** `list` shows `radar_station` (mesh, scenery) and `test_dragon`
(mesh, creature).

## 3. Tier 2 — articulated (radar_station)

```bash
asset-gen run --asset radar_station --dry-run
asset-gen run --asset radar_station
asset-gen status --asset radar_station
```

**Pass criteria:**

1. `output/assets/radar_station/articulation.json` exists and `parts` has > 1 entry.
2. In `articulation.json`, `diagnostics` does **not** say "joint keys not
   recognized". If it does, record the listed `npz_keys` verbatim and stop —
   the Particulate `pred.npz` schema differs from the parser's guesses.
3. At least one part has a non-fixed joint with a non-zero `range`.
4. `output/assets/radar_station/animations/articulated.glb` and
   `frames/articulated/*.png` (24 frames) exist.
5. `mesh_report.json` reports `animation_type: articulated (Particulate joints)`.

## 4. Tier 3 — rigged (test_dragon)

```bash
asset-gen run --asset test_dragon
asset-gen status --asset test_dragon
```

**Pass criteria:**

1. `output/assets/test_dragon/rigged.glb` exists.
2. `output/assets/test_dragon/model.glb` exists and contains an armature
   with skin weights (verify by opening in Blender or `blender --background
   --python-expr` listing objects; a plain static mesh = FAIL).
3. `mesh_report.json` reports `animation_type: rigged (UniRig)`.

**Expected limitation:** no motion clips for rigged assets yet (motion
needs UniMate, not wired up). A static render is a PASS here; only the
missing armature/skin is a FAIL.

## 5. MP4 verification (all tiers)

Encode every clip's frames to MP4:

```bash
cd ~/animation-test
for asset in radar_station test_dragon player_jet; do
  [ -d "output/assets/$asset/frames" ] || continue
  mkdir -p "output/assets/$asset/previews"
  for clip in output/assets/$asset/frames/*/; do
    name=$(basename "$clip")
    ffmpeg -y -framerate 24 -i "output/assets/$asset/frames/$name/%04d.png" \
      -c:v libx264 -pix_fmt yuv420p -movflags +faststart \
      "output/assets/$asset/previews/$name.mp4"
  done
done
```

Sanity-check each file before watching:

```bash
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames \
  -show_entries format=duration output/assets/radar_station/previews/articulated.mp4
```

**Pass:** `h264`, 512×512, 24 fps, 24 frames, duration ≈ 1.0 s.

Then watch each MP4 (e.g. with a video-watching tool, motion mode) and judge:

| Asset / clip | Pass looks like |
|---|---|
| radar_station / articulated | Dish rotates through its joint range; base and mast stay perfectly still |
| player_jet / turntable | Continuous one-direction spin, no jumps |
| player_jet / bank_left, bank_right | Opposite tilts, return to level |
| player_jet / pitch_up | Nose rises, then returns |
| player_jet / idle | Gentle bob only, no drift |
| test_dragon (any) | Static render is a PASS (no motion clips yet) |

**Universal checks:** last frame flows into the first with no snap (seamless
loop); the whole object stays inside the frame at every angle; motion reads
as continuous, not a slideshow. Note: H.264 has no alpha — the transparent
PNG background renders black in MP4. That is expected and not a failure.

## 6. Regression check (whole-object path untouched)

```bash
asset-gen run --asset player_jet --dry-run   # reference, mesh, blender, pack
python3 -m unittest discover -s tests        # from a repo checkout
```

**Pass:** dry-run shows the original four stages; unit tests all pass.

## 7. Report

Fill in and paste back:

```text
Environment: GPU model / VRAM free at start / driver OK (yes/no)
Install: doctor --deep OK?  models CACHED?
Tier 2 radar_station: stages DONE?  parts count: __  joints parsed (yes/no,
  diagnostics: __)  articulated.mp4 watched: dish rotates / static / broken
Tier 3 test_dragon: rigged.glb?  armature+skin present?  model.glb?
MP4: ffprobe lines for each clip + one-line verdict per clip
Regression: dry-run stages + unit test count
Failures: stage name + last 10 lines of its log, verbatim
```

## Troubleshooting

- CUDA OOM / GPU busy: unload the model server, retry. Never kill processes.
- DINOv3 encoder error: gated model — accept terms, `hf auth login`.
- HTTP 429 from Hugging Face: wait, retry (cached runs use `HF_HUB_OFFLINE`).
- Missing runtime: `asset-gen setup --component <tools|image|cuda|trellis|articulate|rig>`.
- Stage failed: read the tail of `output/assets/<id>/logs/<stage>.log` first.
