# Automatic skeleton / bone rig generation and skinning for arbitrary 3D meshes

## What open-source automatic rigging tools/models exist?

### Takeaway
The credible open-source field is dominated by 2025 autoregressive template-free riggers — UniRig/SkinTokens (VAST/Tsinghua), RigAnything (Adobe/UC San Diego), and Puppeteer/MagicArticulate (Seed/ByteDance) — plus the older RigNet baseline and humanoid-only tools such as Make-It-Animatable and HumanRig. No distinct open-source mesh auto-rigger was confirmed under the names PARIS, DiffRig, AniMesh, or SkeletonGen.

### Cited findings
- UniRig is the official SIGGRAPH 2025 (TOG) implementation from Tsinghua University and Tripo/VAST, with two stages: autoregressive skeleton prediction via Skeleton Tree Tokenization, then Bone-Point Cross Attention skinning-weight and bone-attribute prediction; skeleton and skinning are marked available in the current release, while bone-attribute prediction is coming soon — [UniRig GitHub](https://github.com/VAST-AI-Research/UniRig).
- UniRig's Hugging Face model card states the released checkpoint is the skeleton-and-skinning component trained on Articulation-XL2.0, and that skinning-weight and Rig-XL/VRoid models were to be released separately; this is contradicted in part by the current GitHub README, which marks automated skinning prediction as available — [VAST-AI/UniRig Hugging Face](https://huggingface.co/VAST-AI/UniRig); contradicted by [UniRig GitHub](https://github.com/VAST-AI-Research/UniRig).
- SkinTokens/TokenRig is described by VAST as the successor to UniRig, unifying skeleton and skinning into a single autoregressive token sequence, with pretrained TokenRig and SkinTokens models on Hugging Face — [SkinTokens GitHub](https://github.com/VAST-AI-Research/SkinTokens).
- RigAnything is a SIGGRAPH TOG 2025 template-free autoregressive transformer that probabilistically generates joints, skeleton topologies, and skinning weights without predefined templates — [RigAnything GitHub](https://github.com/Isabella98Liu/RigAnything).
- RigNet (SIGGRAPH 2020) is an end-to-end method that, given a 3D character mesh, predicts a skeleton matching animator expectations in joint placement and topology and estimates surface skin weights from the predicted skeleton — [RigNet project page](https://zhan-xu.github.io/rig-net).
- Puppeteer (NeurIPS 2025 Spotlight) first automatically generates skeletal structures and skinning weights for a 3D object, then animates the rigged model with video guidance; its repository is Apache-2.0 licensed and provides rigging and FBX-export demos — [Puppeteer GitHub](https://github.com/Seed3D/Puppeteer).
- MagicArticulate (CVPR 2025) is the predecessor rigging system from the same Seed team, using autoregressive skeleton generation and functional-diffusion skinning prediction, and is Apache-2.0 licensed — [MagicArticulate GitHub](https://github.com/Seed3D/MagicArticulate).
- Make-It-Animatable (MIA, CVPR 2025 Highlight) is a humanoid-character framework that generates bones, skinning weights, and pose-ready structure; MIA v2 uses the Hunyuan3D 2.1 ShapeVAE backbone and supports only mesh inputs — [Make-It-Animatable GitHub](https://github.com/jasongzy/Make-It-Animatable).
- HumanRig (CVPR 2025 Highlight) is built on a dataset of 11,434 T-posed humanoid meshes with a uniform skeleton topology, and predicts a refined skeleton and skinning weights with a Mesh-Skeleton Mutual Attention Network — [HumanRig project page](https://c8241998.github.io/HumanRig).
- TARig (2023) is a template-aware neural rigging method for humanoid characters, using a widely used humanoid template with 21 primary joints plus adaptively generated secondary joints — [TARig GitHub](https://github.com/jingma-git/TARig-1).
- Blender's built-in Rigify is a meta-rig system, not a mesh-detecting auto-rigger: the user adds a predefined meta-rig, manually edits bone positions to match the geometry, then clicks Generate Rig — [Blender 5.3 Rigify basics](https://docs.blender.org/manual/en/latest/addons/rigify/basics.html).
- Mixamo, the closed baseline, is not open source: Adobe states the auto-rigger and animation libraries are for bipedal humanoids only — [Adobe Mixamo FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html).
- PARIS3D, the closest confirmed "PARIS" project, is an ECCV 2024 part/semantic segmentation method for point clouds, not a skeleton/skinning rigger — [PARIS3D GitHub](https://github.com/AmrinKareem/PARIS3D).
- DiffusionRig (Adobe, CVPR 2023) learns personalized priors for facial appearance editing from portrait photos, not general mesh skeleton generation — [Adobe diffusion-rig GitHub](https://github.com/adobe-research/diffusion-rig).
- Adobe's diffusion-based rigging paper "How to Train Your Dragon" infers a rig for an image character from 3–5 example frames in different poses with corresponding skeletal information, rather than generating a skeleton from a mesh — [TrainDragon project page](https://traindragondiffusion.github.io).
- AnimateAnyMesh is a feed-forward text-driven 4D mesh-animation framework based on DyMeshVAE and vertex trajectories, not a skeleton-plus-skinning rigger — [AnimateAnyMesh project page](https://animateanymesh.github.io/AnimateAnyMesh).
- ASMR (2025) predicts an optimal skeleton and skinning weights for character meshes using skeletal motion data and a 2D generative prior, accommodating arbitrary mesh and skeleton configurations; no official open-source code release was confirmed in the searches — [ASMR paper](https://arxiv.org/abs/2503.13579).

### Inferences
- For a local Linux pipeline, the shortlist that actually fits "skeleton + skin weights from a mesh, usable in Blender/Godot" is UniRig, SkinTokens, RigAnything, Puppeteer, and RigNet as a baseline; MIA, HumanRig, TARig, and Rigify are narrower or more manual.
- The 2025 tools are research code, not production DCC plugins: most ship as Python inference scripts plus separate Blender/`bpy` export steps rather than a single maintained Blender add-on.
- Diffusion-based rigging in this area mostly means image/3DGS character rigging or skinning refinement, not a general replacement for mesh skeleton generation.

### Gaps
- No authoritative open-source repository was found for a tool literally named "SkeletonGen"; SkelGen4D and "Animator-Centric Skeleton Generation on Objects with Fine-Grained Details" (2026) appeared instead, but code availability and license were not confirmed.
- No official code release was confirmed for ASMR, despite the paper existing.
- The license of Make-It-Animatable was not confirmed from its GitHub/Hugging Face pages in the extracts; a secondary research note claimed it should be excluded for commercial use because of Mixamo/Hunyuan training data, but that claim was not verified against an authoritative license page.
- RigNet, HumanRig, and TARig licenses were not confirmed from the extracted authoritative pages.

## Which work on non-human / non-character objects (vehicles, animals, props) vs only biped characters?

### Takeaway
UniRig, RigAnything, Puppeteer/MagicArticulate, and RigNet aim beyond bipeds and cover animals and other articulated characters, but only UniRig explicitly claims inorganic structures. No tool was confirmed as validated for vehicles or hinged inanimate props.

### Cited findings
- UniRig's Hugging Face card describes it as generating skeleton hierarchies and skinning weights for humans, animals, fictional characters, and even inorganic structures, with a single framework aimed at humans, animals, and objects — [VAST-AI/UniRig Hugging Face](https://huggingface.co/VAST-AI/UniRig); supported by [UniRig GitHub](https://github.com/VAST-AI-Research/UniRig).
- RigAnything was trained end-to-end on RigNet and Objaverse data and reports state-of-the-art results across humanoids, quadrupeds, marine creatures, insects, and many more, completing rigging in under a few seconds per shape — [RigAnything paper](https://arxiv.org/html/2502.09615v2).
- RigAnything's comparison table lists it as supporting non-humanoid, template-free, arbitrary-pose rigging, where RigNet is listed without arbitrary-pose support and TARig/Pinocchio as humanoid-oriented — [RigAnything paper v1](https://arxiv.org/html/2502.09615v1).
- RigNet's architecture directly operates on the mesh representation "without making assumptions on shape class and structure," although it was trained on a large diverse set of rigged character models — [RigNet project page](https://zhan-xu.github.io/rig-net).
- Puppeteer's rigging is trained on Articulation-XL2.0, released as 59.4K high-quality rigged samples, and its demo uses examples such as a deer — [Puppeteer GitHub](https://github.com/Seed3D/Puppeteer).
- MagicArticulate was evaluated on Articulation-XL2.0-test and the RigNet ModelResource test set, using large-scale articulation data rather than a single humanoid template — [MagicArticulate GitHub](https://github.com/Seed3D/MagicArticulate).
- Make-It-Animatable is explicitly for humanoid characters: its paper describes making "any 3D humanoid model" animation-ready in under one second — [Make-It-Animatable paper](https://arxiv.org/html/2411.18197v2).
- HumanRig is explicitly for humanoid characters and uses a uniform skeleton topology over T-posed humanoid meshes — [HumanRig project page](https://c8241998.github.io/HumanRig).
- TARig is explicitly "adaptive template-aware neural rigging for humanoid characters" — [TARig GitHub](https://github.com/jingma-git/TARig-1).
- Blender Rigify ships predefined meta-rigs for Basic Human, Basic Quadruped, Human, Cat, Wolf, Horse, and Shark, but the user must still position the meta-rig bones manually — [Blender 5.3 Rigify basics](https://docs.blender.org/manual/en/latest/addons/rigify/basics.html).
- SkinTokens' recommended TokenRig checkpoint is trained on ArticulationXL 2.0 + VRoid Hub + ModelsResource; VRoid is a humanoid-avatar dataset, so the checkpoint's non-humanoid coverage is not established by that training list alone — [SkinTokens GitHub](https://github.com/VAST-AI-Research/SkinTokens).
- Commercial/closed alternatives such as Meshy describe humanoid, quadruped, and a beta "Smart Rig" for non-standard creatures, which shows the market distinguishes these tiers, but these are not open-source evidence — [Meshy auto-rigging guide](https://www.meshy.ai/tutorials/character-auto-rigging-workflow).

### Inferences
- "Non-human" in these papers mostly means animals/creatures with a body plan (quadrupeds, marine animals, insects, dragons), not rigid machinery. A vehicle wheel, door, or prop hinge is an articulation/joint problem with mostly rigid parts, whereas these riggers predict deformable LBS skinning for organic-like meshes.
- For animals, UniRig and RigAnything are the most directly relevant; for humanoids only, MIA is likely faster and more predictable because it uses a fixed Mixamo-style skeleton family.
- Rigify quadruped meta-rigs are a manual fallback when an ML rigger produces a bad animal skeleton, not an automatic alternative.

### Gaps
- No authoritative source confirmed vehicle-specific or prop-specific validation (wheels, doors, drawers, weapons, furniture) for UniRig, RigAnything, Puppeteer, SkinTokens, or RigNet; UniRig's "inorganic structures" claim was not tied to a published vehicle/prop test set in the extracted sources.
- The category breakdown of Articulation-XL2.0 / Rig-XL training data (how much is vehicles, props, tools, machinery vs characters/animals) was not confirmed.
- Whether any rigger handles multiple disconnected components, hard-surface meshes with sharp edges, or meshes whose moving parts are separate objects was not confirmed; part segmentation and articulation inference are out of scope for this subtopic and covered elsewhere.

## What do they output (skeleton hierarchy, skin weights, GLB/FBX usable in Blender/Godot) and what input do they need (segmented parts, point cloud, mesh)?

### Takeaway
All credible tools take a single unsegmented mesh (internally sampled as a point cloud in several cases) and output a joint hierarchy plus per-vertex skinning weights, usually via an intermediate FBX/TXT/NPZ step before a Blender-friendly GLB or FBX. None of the confirmed tools requires user-supplied segmented parts.

### Cited findings
- UniRig accepts `.obj`, `.fbx`, `.glb`, and `.vrm` for skeleton generation and outputs a skeleton `.fbx`; skinning takes an `.fbx` containing the skeleton and outputs a skinned `.fbx`; a merge step combines the result with the original model to produce a fully rigged `.glb` (or FBX/VRM) — [UniRig GitHub](https://github.com/VAST-AI-Research/UniRig).
- UniRig's shape encoder processes the input mesh as a point cloud, and the model autoregressively predicts a skeleton hierarchy; the user-facing input is still a mesh file, not a point cloud — [VAST-AI/UniRig Hugging Face](https://huggingface.co/VAST-AI/UniRig).
- RigAnything accepts `.glb` or `.obj` (OBJ is converted internally to GLB without textures), optionally simplifies the mesh, and writes a simplified GLB, an intermediate NPZ with joints and weights, and a final `*_rig.glb` importable into Blender — [RigAnything GitHub](https://github.com/Isabella98Liu/RigAnything).
- RigNet requires meshes simplified to 1K–5K vertices (named `*_remesh.obj`), saves predicted rigs as `*_rig.txt`, and converts OBJ + rig TXT to FBX using a script run in Maya (`mayapy`) — [RigNet GitHub](https://github.com/zhan-xu/RigNet).
- Puppeteer's rigging demo writes final rig files to `results/final_rigging`, and its export step takes a mesh (example: `deer.obj`) plus a rig TXT and outputs an FBX using `bpy==4.2.0` — [Puppeteer GitHub](https://github.com/Seed3D/Puppeteer).
- Puppeteer's method samples point clouds with normals from the mesh before autoregressive skeleton generation; the user input is a 3D mesh, not a pre-segmented part set — [Puppeteer project page](https://chaoyuesong.github.io/Puppeteer).
- MagicArticulate released a Blender script for reading rig (`.txt`) and mesh (`.obj`) from GLB files, indicating its native rig representation is not itself a directly importable skinned GLB — [MagicArticulate GitHub](https://github.com/Seed3D/MagicArticulate).
- SkinTokens takes a single 3D mesh and generates a complete skeleton hierarchy and skin weights in one token sequence, importable into standard 3D pipelines; its CLI supports using an existing skeleton to generate skin only, preserving original texture/scale, and voxel-based skin postprocessing — [SkinTokens GitHub](https://github.com/VAST-AI-Research/SkinTokens).
- Make-It-Animatable predicts bones, blend (skinning) weights, and pose transformations from character geometry; MIA v2 supports only mesh inputs and includes improved Blender integration — [Make-It-Animatable GitHub](https://github.com/jasongzy/Make-It-Animatable).
- RigNet's output format defines joints with 3D positions, a root joint, parent/child hierarchy lines, and skinning information, rather than a ready-made engine asset — [RigNet GitHub](https://github.com/zhan-xu/RigNet).
- Godot 4 is reported to treat glTF 2.0 (`.glb`/`.gltf`) as the recommended format, with skeleton, skin weights, and animations coming through, and FBX importing natively since Godot 4.3 — [secondary Godot 4 animation-format guide](https://ourcodeworld.com/articles/read/6420/what-animation-files-does-godot-4-use-get-an-ai-rigged-animated-character-into-godot-in-minutes).

### Inferences
- GLB is the practical target for this pipeline: RigAnything and UniRig's merge step already emit it, and Puppeteer/SkinTokens can be routed through Blender (`bpy`) export to GLB. RigNet is the outlier because its FBX path depends on Maya.
- Because several tools simplify the mesh before rigging (RigAnything, RigNet), skin weights computed on a simplified proxy may need transfer to the high-resolution mesh — a step none of the extracted READMEs fully automates for the user's final asset.
- Bone naming, root orientation, up-axis, and leaf-bone conventions are not standardized across tools; a GLB that imports in Blender may still need renaming/axis fixes before Godot retargeting.

### Gaps
- SkinTokens' exact command-line output filename/format was not visible in the extracted README (the example commands were rendered without their arguments); whether it always writes GLB, and whether it preserves textures by default, was not confirmed from the authoritative page.
- Whether UniRig's merged GLB preserves the original texture/materials in all cases, and whether its bone names follow any Godot/Blender convention, was not confirmed.
- No authoritative Godot documentation page was extracted confirming Skeleton3D/skin import behaviour for these specific riggers' GLBs; Godot compatibility above is based on a secondary guide plus the tools' GLB/FBX outputs.
- Whether any tool accepts pre-segmented parts or part labels as an optional input to improve rigging was not confirmed; this may exist in newer controllable-skeleton work but was out of scope to verify here.

## Practical constraints: GPU, license, GitHub/HF availability, maturity, known failure modes

### Takeaway
The RTX 6000 Ada 48GB comfortably exceeds every stated VRAM minimum, but the real constraints are pinned old Python/CUDA/PyTorch stacks, fragile CUDA extensions (`flash-attn`, `spconv`, PyTorch Geometric), `bpy`/GL headless issues, and licenses: UniRig/SkinTokens are MIT and Puppeteer/MagicArticulate are Apache-2.0, while RigAnything is Adobe non-commercial research only.

### Cited findings
- UniRig requires Python 3.11 and PyTorch ≥2.3.1, installs CUDA-specific `spconv`, `torch_scatter`, and `torch_cluster`, and notes a high chance of `flash_attn` installation errors; generation needs a CUDA GPU with at least 8GB VRAM — [UniRig GitHub](https://github.com/VAST-AI-Research/UniRig).
- UniRig is MIT-licensed (2025, VAST-AI-Research) — [UniRig LICENSE via GitHub API](https://api.github.com/repos/VAST-AI-Research/UniRig/license).
- SkinTokens requires an NVIDIA GPU with at least 14GB memory, Python ≥3.11, CUDA Toolkit ≥12.1, and `flash-attn`; its code is MIT-licensed and its pretrained models are on Hugging Face — [SkinTokens GitHub](https://github.com/VAST-AI-Research/SkinTokens).
- RigAnything recommends Python 3.11 with PyTorch/CUDA 12.x, downloads its checkpoint from Hugging Face (`Isabellaliu/RigAnything`), imports Blender's `bpy` (PyPI `bpy` or system Blender), and may need OSMesa/Xvfb and `libgl1` on headless Linux; inference uses `cuda:0` and the README advises simplifying the mesh if VRAM is insufficient — [RigAnything GitHub](https://github.com/Isabella98Liu/RigAnything).
- RigAnything is under the Adobe Research License, whose rights may be exercised for noncommercial research purposes — [RigAnything LICENSE.md](https://github.com/Isabella98Liu/RigAnything/blob/main/LICENSE.md).
- Puppeteer uses Python 3.10, PyTorch 2.1.1, and CUDA 11.8, plus `flash-attn`, `torch-scatter`, and PyTorch3D wheels pinned to that stack, and requires `bpy==4.2.0` for FBX export; its checkpoints are on Hugging Face — [Puppeteer GitHub](https://github.com/Seed3D/Puppeteer).
- MagicArticulate also uses Python 3.10.13 / PyTorch 2.1.1 / CUDA 11.8 with `flash-attn==2.6.3`, and its README states inference requires 4.6GB VRAM and takes 1–2 seconds per inference on its evaluation setup — [MagicArticulate GitHub](https://github.com/Seed3D/MagicArticulate).
- RigNet's tested setup is Ubuntu 22.04 / CUDA 11.3 with Python 3.7, PyTorch 1.12.0, and PyTorch Geometric 1.7.2, and its checkpoints are distributed via Google Drive rather than Hugging Face — [RigNet GitHub](https://github.com/zhan-xu/RigNet).
- Make-It-Animatable uses Python 3.11 and downloads pretrained models and a Mixamo dataset from Hugging Face, with an online HF Space demo — [Make-It-Animatable GitHub](https://github.com/jasongzy/Make-It-Animatable).
- UniRig is a progressive release: the repository states components are being released progressively and points to SkinTokens as the successor, while SkinTokens itself had only 4 commits in the extracted repository view — [UniRig GitHub](https://github.com/VAST-AI-Research/UniRig); [SkinTokens GitHub](https://github.com/VAST-AI-Research/SkinTokens).
- UniRig's two-stage design makes skinning depend on skeleton accuracy: a secondary guide summarizing the README warns that a bad skeleton (e.g. a missing tail or wing bone) gives bad weights, and that a skeleton-only merge gives no skinning at all — [secondary UniRig guide](https://supavoxel.com/models/unirig).
- Puppeteer's paper states RigNet struggles with complex mesh topologies due to carefully crafted features and restrictive orientation requirements, and that MagicArticulate's functional-diffusion skinning is computationally inefficient and generalizes poorly across datasets — [Puppeteer paper](https://arxiv.org/html/2508.10898v1).
- A 2025 comparison table in the RigAnything paper lists RigNet at about 120s per rig versus RigAnything at about 2s, with RigNet lacking arbitrary-pose support in that comparison — [RigAnything paper v1](https://arxiv.org/html/2502.09615v1).
- A later skinning-refinement paper reports that automatic-rigging predictors including UniRig, Make-It-Animatable, and RigNet place skeletons in seconds but their skinning weights can animate poorly, producing candy-wrapper twisting and volume collapse at joints — [PIS skinning-refinement paper](https://arxiv.org/html/2612.10443v1).
- TARig's own README warns that its skinning weights might not meet industry standard and recommends Maya's Geodesic Voxel Binding (GVB) for final skinning — [TARig GitHub](https://github.com/jingma-git/TARig-1).

### Inferences
- The user's Python 3.12 will not match any of these stacks directly: separate conda environments are needed (3.11 for UniRig/RigAnything/SkinTokens/MIA, 3.10 for Puppeteer/MagicArticulate, 3.7 for RigNet), and CUDA 11.8-era wheels are the largest porting risk on a modern driver.
- 48GB VRAM removes memory as a blocker for single-asset inference, but batch rigging, beam search (`--num_beams 10` default in SkinTokens), and high face counts after simplification still need testing.
- For a commercial or shipped-game pipeline, RigAnything should be treated as research-only despite its quality; UniRig/SkinTokens (MIT) and Puppeteer/MagicArticulate (Apache-2.0) are the permissively licensed options, subject to verifying third-party dependency licenses (e.g. Michelangelo, Qwen3, Hunyuan components).
- Expect a human QA step: inspect the skeleton, re-run with a different seed if bones are missing, and expect to fix or re-paint weights at joints regardless of tool.

### Gaps
- Licenses were not confirmed for RigNet, Make-It-Animatable, HumanRig, or TARig from authoritative pages; MIA's use of Mixamo/Hunyuan-trained weights may impose additional terms beyond the repo license.
- No independent, cross-tool benchmark on the user's own asset types (vehicles, props, hard-surface, non-neutral poses, high-poly meshes) was found; published numbers are on Articulation-XL2.0, RigNet ModelResource, VRoid, and similar character-heavy sets.
- Whether SkinTokens' 14GB requirement and default beam search fit comfortably in a batch pipeline, and its actual runtime per asset, were not confirmed from the authoritative README.
- Failure rates, success rates, and typical cleanup time per tool were not published in authoritative sources; available warnings are qualitative.
- Godot 4.5-specific import behaviour (bone limits, influence counts, leaf bones, AnimationPlayer binding) for UniRig/RigAnything/SkinTokens GLBs was not tested or confirmed by an authoritative source.
