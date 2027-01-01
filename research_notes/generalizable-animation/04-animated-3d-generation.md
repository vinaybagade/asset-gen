# End-to-end AI generation of animated 3D assets

## What open-source models/projects generate animated 3D directly?

### Takeaway
No confirmed open-source model does the full text/image → rigged, animated mesh in one feed-forward pass at TRELLIS.2 quality. The open field splits into static generators (TRELLIS.2, Hunyuan3D, Shap-E), static-mesh → animation (Animate3D, Puppeteer), video → 4D (SV4D 2.0, L4GM, 4Diffusion, 4DGen), and rigged-mesh → text-to-motion (UniMate, HY-Motion). “X-animator” could not be confirmed as a distinct project; the close matches are Animate-X (2D video) and AnimaX (3D, code not yet released).

### Cited findings
- Animate3D animates any static 3D model (mesh or Gaussian Splatting) using a multi-view video diffusion model conditioned on multi-view renderings, followed by reconstruction and 4D-SDS refinement; code and pretrained models were released 2024-10-10 and mesh animation was claimed to take about 15 minutes, with FBX examples for Blender — [Authoritative source](https://github.com/yanqinJiang/Animate3D)
- 4DGen supports text-to-4D and image-to-4D by chaining Stable Diffusion XL → Stable Video Diffusion → 4D Gaussian generation, and also accepts a user-specified monocular video as motion; code was first released 2023-12-28 and text/image functions were updated 2024-02-14 — [Authoritative source](https://github.com/VITA-Group/4DGen)
- L4GM produces animated 3D Gaussians from a single-view video in a single feed-forward pass taking about one second; inputs must be background-removed and cropped to 256×256, and pretrained recon/interp weights are on Hugging Face — [Authoritative source](https://github.com/nv-tlabs/L4GM-official)
- SV4D 2.0 (released 2025-05-20 in Stability AI's generative-models repo) generates 48 frames (12 video frames × 4 camera views) at 576×576 from a 12-frame input video, ideally a white-background moving object; the original SV4D generated novel views from a monocular video and optimized a dynamic NeRF — [Authoritative source](https://github.com/Stability-AI/generative-models); [Authoritative source](https://sv4d.github.io)
- 4Diffusion generates spatially-temporally consistent 4D content from a monocular video using a multi-view video diffusion model (4DM), then optimizes a 4D representation; its code targets Python 3.10.0 / PyTorch 2.0.1 / CUDA 11.8 — [Authoritative source](https://github.com/aejion/4Diffusion)
- Puppeteer (NeurIPS 2025 Spotlight, ByteDance Seed / NTU) takes a static 3D object, automatically generates skeleton and skinning weights, then animates the rigged model with video guidance through differentiable optimization; FBX export was added 2025-09-10 — [Authoritative source](https://github.com/Seed3D/Puppeteer)
- UniMate is a unified text-to-motion model for rigged characters/skeletons, not a mesh generator: training and inference code were released 2026-09-06, preview checkpoints 2026-09-27, and a `rig_preprocess` step for user-supplied GLB/glTF/FBX rigs 2026-10-05 — [Authoritative source](https://github.com/Friedrich-M/UniMate)
- HY-Motion 1.0 generates skeleton-based 3D human motion from text using DiT/flow matching; the 1.0B model and 0.46B Lite were released 2025-12-30 with inference code and pretrained models — [Authoritative source](https://github.com/Tencent-Hunyuan/HY-Motion-1.0)
- AnimaX animates diverse articulated meshes with arbitrary skeletons from a text motion prompt via joint video-pose diffusion, triangulated to 3D joints and converted by inverse kinematics, trained on 160,000 rigged sequences; its repo as extracted lists only the 2025-06-25 technical report and “Stay tuned!” for code/model release — [Authoritative source](https://github.com/anima-x/anima-x); [Authoritative source](https://anima-x.github.io)
- Animate-X is a 2D character-image animation framework (reference image + driving pose/video → video), not a 3D-mesh generator, and its GitHub repo is the official ICLR 2025 implementation — [Authoritative source](https://github.com/antgroup/animate-x); [Authoritative source](https://arxiv.org/abs/2410.10306)
- TRELLIS.2 is image-to-3D only in its official repo: a 4B-parameter model generating textured O-Voxel assets at 512³–1536³ with PBR attributes, with no animation/rig output described — [Authoritative source](https://github.com/microsoft/TRELLIS.2)
- Hunyuan3D-2.1 is likewise a static asset system (image-to-shape + PBR texture); full weights and training code were released 2025-06-13, but no animation output is described in its repo — [Authoritative source](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1)
- Shap-E generates static textured meshes / NeRFs from text or a single image via conditional 3D implicit functions; no rig or animation is described — [Authoritative source](https://github.com/openai/shap-e)
- Animate124 animates one in-the-wild image into a dynamic NeRF “3D video” from textual motion descriptions in three stages (static, video-diffusion motion, personalized fine-tuning), rather than exporting a rigged mesh — [Authoritative source](https://github.com/HeliosZhao/Animate124)
- Meshy and Tripo offer hosted auto-rigging/animation (e.g. Meshy 600+ motions; Tripo rigging/animation workflows) but are closed, API/hosted services with no open weights found — [Secondary source](https://trellis2.app/blog/meshy-ai-vs-trellis-vs-tripo); [Secondary source](https://martinolszanecki-dot.github.io/ai3dtracker/vs/meshy-vs-tripo)

### Inferences
- The realistic local replacement for “FLUX → TRELLIS.2 → Blender whole-object animation” is a chain, not a single model: static generation, then a separate animation stage (Animate3D / Puppeteer / UniMate / video→4D), then Blender/Godot export cleanup.
- “4D generation” and “animated mesh generation” are different deliverables: SV4D, L4GM, 4Diffusion and Animate124 mainly produce dynamic Gaussians/NeRFs or novel-view video, whereas Animate3D (FBX mesh), Puppeteer (FBX rigged mesh) and UniMate (skeletal motion for an existing rig) are closer to a game asset.
- AnimaX is the closest design to “text + rigged mesh → mesh animation without per-skeleton retraining,” but it was not runnable from the extracted repo, so it cannot yet replace anything locally.

### Gaps
- No source was found confirming a project literally named “X-animator” / “XAnimator” for 3D mesh animation; searches returned unrelated Roblox/Qt tools and the Animate-X / AnimaX projects above.
- No source was found confirming any open model that generates a rigged, skinned, animated mesh directly from text or a single image without a separate static-mesh, rig, or video input.
- License and GPU/VRAM requirements were not confirmed from authoritative pages for Animate3D, 4DGen, L4GM, 4Diffusion, SV4D 2.0, Animate124, or AnimaX; they are listed under the next question only where a source states them.

## Do they support arbitrary objects or only characters/animals? Can a user specify or control the motion?

### Takeaway
Arbitrary-object support exists mainly in static→animation and video→4D systems (Animate3D, Puppeteer, L4GM, SV4D); text-to-motion systems are broader than human-only but still skeleton-bound (UniMate) or human-only (HY-Motion). Motion control is usually either a free-text prompt (weak, stochastic) or an input video (strong but requires a video), not keyframe/joint-level control except in UniMate-style motion editing.

### Cited findings
- Animate3D is framed as animating “any static 3D model,” conditioned on the static model's multi-view renderings and a text prompt; the extracted README supports mesh in `.obj` format only and also Gaussian Splatting models — [Authoritative source](https://github.com/yanqinJiang/Animate3D); [Authoritative source](https://arxiv.org/html/2407.11398v2)
- Puppeteer is described as automatic rigging and animation of 3D objects generally (not human-only), using video guidance for motion — [Authoritative source](https://github.com/Seed3D/Puppeteer)
- UniMate's UniML3D dataset covers 13,769 text-paired motion clips on 7,430 skeletons across bipedal, quadrupedal, avian, marine, insectoid, serpentine, and articulated rigid-object topologies — [Authoritative source](https://github.com/Friedrich-M/UniMate)
- HY-Motion 1.0 is explicitly a text-to-3D **human** motion model, so it does not cover arbitrary objects or non-humanoid rigs — [Authoritative source](https://github.com/Tencent-Hunyuan/HY-Motion-1.0)
- L4GM takes a single-view video of an animated object and reconstructs 4D Gaussians; its training data were rendered animated Objaverse objects, so motion is copied from the input video rather than specified by text — [Authoritative source](https://github.com/nv-tlabs/L4GM-official)
- SV4D / SV4D 2.0 take a monocular video of a (ideally single, white-background) moving object and generate novel views / 4D content; motion control is therefore the input video, not a text prompt — [Authoritative source](https://sv4d.github.io); [Authoritative source](https://github.com/Stability-AI/generative-models)
- 4Diffusion takes a monocular video plus a text prompt for multi-view video generation and 4D optimization, so text influences appearance/style more directly than it dictates exact joint motion — [Authoritative source](https://github.com/aejion/4Diffusion)
- 4DGen defines grounded 4D generation around a monocular video sequence and states the video can be user-specified, giving motion control by supplying the video (or by generating one via Stable Video Diffusion) — [Authoritative source](https://github.com/VITA-Group/4DGen)
- AnimaX is presented as category-agnostic / arbitrary-skeleton animation from a textual motion prompt, but requires a rigged articulated mesh as input and was not yet code-released in the extracted repo — [Authoritative source](https://anima-x.github.io); [Authoritative source](https://github.com/anima-x/anima-x)
- UniMate's ComfyUI wrapper describes text-driven motion for quadrupeds, birds, insects, dragons and humanoids from a rigged mesh, and the UniMate model card via that wrapper reports in-betweening, text-guided joint editing and motion expansion support — [Secondary source](https://github.com/visualbruno/ComfyUI-UniMate)
- Animate124 uses textual motion descriptions (e.g. “a panda is dancing”) to drive a dynamic NeRF from one image, but motion is learned through video-diffusion priors rather than a controllable skeleton — [Authoritative source](https://github.com/HeliosZhao/Animate124)

### Inferences
- For non-character props (machines, vehicles, plants, inanimate articulated objects), the plausible local routes are Animate3D on a TRELLIS.2 mesh or video→4D (L4GM/SV4D 2.0) from a generated or filmed reference video; UniMate/HY-Motion do not solve arbitrary rigid-object articulation without a suitable rig.
- “Text prompt” control in Animate3D, AnimaX and UniMate is semantic (what kind of motion), not deterministic: no extracted source showed reliable keyframe, trajectory, or per-joint specification for those models.
- Video-as-motion-specification (4DGen, L4GM, SV4D, Puppeteer) gives the strongest motion fidelity, at the cost of needing a good single-view reference video first.

### Gaps
- No authoritative source was extracted confirming whether Animate3D or Puppeteer handle multi-object scenes, soft/rigid inanimate articulation reliably, or produce editable skeletons (vs. baked deformation) for arbitrary props.
- No authoritative source was extracted confirming UniMate's handling of arbitrary user rigs beyond the `rig_preprocess` announcement and review step; failure modes for unusual skeletons were only described in secondary commentary.
- No source was found confirming a text-prompted, arbitrary-object, rigged-mesh generator with joint-level motion control.

## Quality, resolution, license, GPU requirements, GitHub/HF availability, maturity vs TRELLIS.2

### Takeaway
TRELLIS.2 remains the maturity/quality benchmark for the static stage (MIT, 4B, 512³–1536³, ~3–60s on H100, ≥24GB VRAM). Every animated alternative is either lower-resolution, slower/optimization-based, video-dependent, research-only licensed, or not yet released — none matches TRELLIS.2's combination of resolution, speed, permissive license and export readiness.

### Cited findings
- TRELLIS.2: 4B parameters, 512³ in ~3s, 1024³ in ~17s, 1536³ in ~60s (tested on NVIDIA H100), Linux-only tested, NVIDIA GPU with at least 24GB memory, Python ≥3.8, CUDA Toolkit 12.4 recommended; the model/code license is MIT — [Authoritative source](https://github.com/microsoft/TRELLIS.2); [Secondary source](https://trellis2.app/blog/how-to-use-trellis-2)
- Hunyuan3D-2.1: shape generation needs 10GB VRAM, texture 21GB, shape+texture 29GB total; tested with Python 3.10 / PyTorch 2.5.1+cu124; shape (3.3B) and paint (2B) weights are on Hugging Face — [Authoritative source](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1)
- HY-Motion 1.0 needs a minimum of 26GB VRAM (1.0B) / 24GB (0.46B Lite); the repo advises `--num_seeds=1`, prompts under 30 words and motion under 5 seconds to reduce VRAM — [Authoritative source](https://github.com/Tencent-Hunyuan/HY-Motion-1.0)
- SV4D 2.0 operates at 576×576 and 12 input frames (48 output frames across 4 views); its repo provides low-VRAM flags (`--encoding_t=1`, `--decoding_t=1`, lower `--img_size`) and a Python 3.10 environment, and labels the release “For research purposes” — [Authoritative source](https://github.com/Stability-AI/generative-models)
- L4GM is feed-forward and fast (~1 second for 4D inference as claimed) but inputs are 256×256 background-removed video crops and outputs are 3D Gaussians, not a textured game mesh — [Authoritative source](https://github.com/nv-tlabs/L4GM-official)
- Animate124's first three stages need 40GB VRAM and the final stage 80GB VRAM, exceeding an RTX 6000 Ada 48GB for the full pipeline as documented — [Authoritative source](https://github.com/HeliosZhao/Animate124)
- Puppeteer's repo is Apache-2.0 licensed (GitHub About/Resources), uses Python 3.10 / PyTorch 2.1.1 / CUDA 11.8, and exports rigged meshes to FBX; the extracted README does not state a VRAM requirement — [Authoritative source](https://github.com/Seed3D/Puppeteer)
- UniMate's training/inference code was released 2026-09-06 and preview checkpoints 2026-09-27 on Hugging Face; its configs train at 60 frames per clip; the code is MIT while the checkpoints are CC BY-NC 4.0 (non-commercial) per its ComfyUI wrapper / model-card reporting — [Authoritative source](https://github.com/Friedrich-M/UniMate); [Secondary source](https://github.com/visualbruno/ComfyUI-UniMate)
- Animate3D (NeurIPS 2024) released code, pretrained models and training data (MV-Video on Hugging Face) in Oct 2024 and claims mesh animation in ~15 minutes; no VRAM, resolution, or license was stated in the extracted README — [Authoritative source](https://github.com/yanqinJiang/Animate3D)
- 4DGen and 4Diffusion are older research pipelines (2023–2024) built on PyTorch 1.12–2.0 / CUDA 11.x-era stacks and Google Drive / Hugging Face checkpoint distribution, with no VRAM or license stated in the extracted READMEs — [Authoritative source](https://github.com/VITA-Group/4DGen); [Authoritative source](https://github.com/aejion/4Diffusion)
- Shap-E is an older (2023) static model with GitHub code and Hugging Face weights, but no animation, PBR, or high-resolution claims comparable to TRELLIS.2 in its repo — [Authoritative source](https://github.com/openai/shap-e)

### Inferences
- On a 48GB RTX 6000 Ada, TRELLIS.2, Hunyuan3D-2.1 and HY-Motion fit their stated minimums; Animate124 does not fit its documented final stage, and the undocumented animated pipelines (Animate3D, 4Diffusion, Puppeteer) would need empirical VRAM testing.
- License is a practical blocker for commercial/game use in UniMate (CC BY-NC checkpoints) and SV4D 2.0 (“research purposes”), unlike TRELLIS.2's MIT and Puppeteer's Apache-2.0 code.
- Resolution is the clearest quality gap: TRELLIS.2's 1024³–1536³ textured mesh vs. L4GM's 256×256 input and SV4D 2.0's 576×576 novel-view video imply lower-fidelity animated outputs even before reconstruction losses.

### Gaps
- GPU/VRAM, license, output resolution and runtime were not confirmed from authoritative pages for Animate3D, 4DGen, 4Diffusion, L4GM, SV4D 2.0 (license), AnimaX, or Animate124 (license); searches for these details returned no authoritative statement.
- No head-to-head benchmark (same prompt, same GPU, mesh quality / animation quality / export success) between any animated model and TRELLIS.2 + Blender was found; comparisons above are based on each project's own stated specs.
- Hunyuan3D-2.1's model-weight license terms (including any regional or scale restrictions reported second-hand) were not confirmed from its repo extract.
- Whether TRELLIS.2's stated 24GB minimum and H100 timings hold on an RTX 6000 Ada 48GB with Python 3.12 was not confirmed; the official repo states Python ≥3.8 and verification on A100/H100 only.

## Are there hybrid approaches (generate static mesh, then animate with a separate video-diffusion / motion model)?

### Takeaway
Yes — hybrids are the dominant, actually-available pattern. The strongest local candidates are: TRELLIS.2/Hunyuan3D static mesh → Animate3D (text-prompted mesh animation, FBX) or → Puppeteer (auto-rig + video-guided animation, FBX); and static mesh → UniRig/rig → UniMate/HY-Motion text-to-motion. Video→4D hybrids (generate a video first, then L4GM/SV4D 2.0/4DGen) produce Gaussians/NeRFs, not rigged meshes.

### Cited findings
- Animate3D is explicitly a hybrid: it takes an off-the-shelf static 3D model (the paper's motivation is to reuse fast 3D generation/reconstruction models), conditions multi-view video diffusion on its renderings, then reconstructs motion and refines with 4D-SDS into mesh animation — [Authoritative source](https://github.com/yanqinJiang/Animate3D)
- Puppeteer is a hybrid: static 3D object → predicted skeleton + skinning → video-guided differentiable animation, aiming to turn static models into animated assets without manual rigging — [Authoritative source](https://github.com/Seed3D/Puppeteer)
- 4DGen is a text/image → video → 4D hybrid: Stable Diffusion XL generates the image, Stable Video Diffusion generates the video, and the 4D stage consumes the monocular video (or a user-supplied one) — [Authoritative source](https://github.com/VITA-Group/4DGen)
- SV4D / SV4D 2.0 are video → multi-view video → 4D hybrids: a monocular video is expanded to temporally consistent novel views, then optimized into a dynamic NeRF / 4D asset, without SDS optimization in the original SV4D design — [Authoritative source](https://sv4d.github.io); [Authoritative source](https://github.com/Stability-AI/generative-models)
- L4GM is a video → 4D hybrid with no diffusion stage at inference: a single-view video is reconstructed feed-forward into animated 3D Gaussians, optionally upsampled by a separate interpolation model — [Authoritative source](https://github.com/nv-tlabs/L4GM-official)
- Animate124 is an image → static NeRF → dynamic NeRF hybrid: a static model is first optimized from the reference image, then a video diffusion model learns motion, then a personalized prior reduces drift — [Authoritative source](https://github.com/HeliosZhao/Animate124)
- UniMate is a rig → motion hybrid: it does not generate the mesh; `rig_preprocess` converts an existing rigged GLB/glTF/FBX into an animatable asset and the sampler generates text-conditioned skeletal motion for it — [Authoritative source](https://github.com/Friedrich-M/UniMate)
- A TRELLIS.2 + UniRig community studio pairs TRELLIS.2 image-to-3D with UniRig rigging and UniMate/Kimodo text-to-motion, with UniMate checkpoints flagged CC BY-NC 4.0 — [Secondary source](https://github.com/yoslo59/TRELLIS-Studio)
- HunyuanVideo is a large open text/image-to-video model (13B parameters as reported second-hand) that could serve as the video stage in a video→4D hybrid, but no extracted source showed a released HunyuanVideo → SV4D/L4GM pipeline — [Secondary source](https://stable-diffusion-art.com/hunyuan-video); [Authoritative source](https://huggingface.co/tencent/HunyuanVideo)

### Inferences
- The hybrid that preserves the current pipeline's strengths (FLUX image → TRELLIS.2 high-resolution textured mesh) and adds the most game-usable animation is static mesh → Animate3D (text-prompted, FBX out) or → Puppeteer (video-guided, FBX out), because both start from the TRELLIS.2 mesh rather than discarding it for a Gaussian/NeRF reconstruction.
- The hybrid that preserves skeletal editability is static mesh → auto-rig (UniRig/Puppeteer) → text-to-motion (UniMate for diverse skeletons, HY-Motion for humans only); it requires the rig to be correct first, which is outside this subtopic's scope.
- Video→4D hybrids are better suited to previewing/prototyping motion or generating novel-view video than to shipping a Godot asset, because their outputs are Gaussians/NeRFs or multi-view video rather than a single skinned mesh with a skeleton.
- No extracted source showed a fully automated, one-command FLUX → TRELLIS.2 → animation pipeline; each hybrid above is a manual multi-repo chain with different Python/PyTorch/CUDA versions (e.g. Puppeteer 3.10/CUDA 11.8, 4Diffusion 3.10/PyTorch 2.0.1, Hunyuan3D-2.1 3.10/PyTorch 2.5.1, TRELLIS.2 PyTorch 2.6/CUDA 12.4).

### Gaps
- No authoritative source was extracted confirming Animate3D's success rate, runtime, or VRAM on TRELLIS.2-generated meshes specifically (its README examples use Rodin/Meshy/Tripo-style meshes).
- No authoritative source was extracted confirming a released, tested HunyuanVideo (or other text-to-video) → SV4D 2.0 / L4GM / 4DGen end-to-end pipeline; the video stage and 4D stage are documented separately.
- Compatibility of the hybrid outputs with Godot 4.5 import (FBX vs. GLB, skeleton naming, skin weights) was not confirmed from authoritative pages; only Blender/FBX or GLB export claims above were sourced.
- Whether UniRig + UniMate can be chained reliably on a TRELLIS.2 mesh without manual joint correction was only reported by a community studio (secondary), not by the UniRig/UniMate authors in the extracted pages.
