# Pipeline ready: real asset test passed

Validated 2026-12-23 on Linux, RTX 6000 Ada (48 GB VRAM), 16 GB system RAM.

The real FLUX -> TRELLIS.2 -> Blender -> Godot pipeline completed successfully.
FLUX generated the jet reference first. The full test then reused that reference
and ran real 1024-cascade reconstruction, PBR texture baking, mobile mesh
preparation, animation rendering, packing and Godot verification.
This was not the procedural smoke fixture.

Run the complete test again:

```bash
cd /home/vbagade/plane
python3 scripts/test_pipeline.py --asset player_jet
```

Unchanged completed stages are reused. A smaller real-model profile is available
with `--quick` (512 reconstruction, 256px frames, three clips).

## Results

- **17 focused unit tests pass**: configuration validation, safe asset identifiers,
  image-only routing, caching/invalidation, failure markers, virtual-environment
  interpreter preservation, packing, export catalog merging and BiRefNet config.
- **Deep CUDA operations pass**: FlashAttention inference, CuMesh initialization
  and readback, and nvdiffrast CUDA rasterization on the RTX 6000 Ada.
- **Real FLUX generation passes**: Klein 4B, 1024 x 1024, seed 1101.
- **Real TRELLIS generation passes**: TRELLIS.2 4B, `1024_cascade`, DINOv3 and
  MIT-licensed BiRefNet preprocessing. The raw textured mesh has 96,833 triangles.
- **Blender 5.3.1 exports pass**:
  - LOD0: 11,760 triangles (budget 12,000).
  - LOD1: 5,880 triangles (budget 6,000).
  - LOD2: 2,450 triangles (budget 2,500).
  - Five animated GLBs: idle, bank_left, bank_right, pitch_up, turntable.
  - 120 RGBA PNG frames at 512 x 512, 24 fps.
  - Five sprite atlases with JSON frame rectangles and timing.
- **Artifact checks pass**: GLB geometry counts, animation channels, visible
  transparent frames, no frame-edge clipping, visible motion, exact atlas pixels.
- **Godot 4.5.1 import and playback pass** for the static model and all five clips:
  `GODOT_ASSET_CHECK_PASSED player_jet scenes=6`.
- The integration command reported `REAL_PIPELINE_TEST_PASSED`.

## Installed and cached

- Local CUDA 12.4 compiler/runtime in `vendor/cuda-12.4`; driver unchanged.
- FLUX environment: PyTorch 2.7.1/cu128.
- TRELLIS environment: PyTorch 2.6.0/cu124, FlashAttention 2.7.3, nvdiffrast,
  nvdiffrec-render, CuMesh, FlexGEMM and o-voxel.
- Required FLUX, TRELLIS, DINOv3 and BiRefNet weights cached on disk.
- Direct GPU model loading avoids accumulating all weights in 16 GB host RAM.
  CUDA 12.4 library paths are applied specifically to TRELLIS.
- Package freezes in `requirements-image.lock.txt`,
  `requirements-trellis.lock.txt`, and `requirements-tools.lock.txt`.
- No system CUDA installation or sudo was used.

## Deliverables

- Real asset: `output/assets/player_jet/`.
- Static model: `output/assets/player_jet/model.glb`.
- Editable source: `output/assets/player_jet/master.blend`.
- Animation GLBs: `output/assets/player_jet/animations/`.
- PNGs and atlases: `output/assets/player_jet/frames/`, `output/assets/player_jet/sheets/`.
- Success report: `output/test-runs/player_jet-full-report.json`.
- Godot preview: `godot-preview/project.godot`, including the real asset under
  `godot-preview/generated/player_jet/`.
- Initial integration log: `output/test-runs/initial-pipeline.log`;
  detailed stage logs live with the asset.

The jet is a draft asset: the reference has extended landing gear and incidental
markings. Visual cleanup, orientation review, moving-part rigging and Android
device profiling remain production art/game work. The tested animations are
rigid whole-aircraft transforms, not articulated landing gear or control surfaces.
