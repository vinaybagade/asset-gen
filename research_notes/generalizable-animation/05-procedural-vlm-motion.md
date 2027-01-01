# Category-agnostic / procedural animation techniques and semantic labeling that could make whole-object and part-level animation generalize to any object, without a full learned rigging stack

## What procedural / physics-based animation techniques apply generically (wind/sway for vegetation, bobbing/rocking for vehicles, idle breathing, cloth, particles, springs, vertex-shader wind in Godot/Blender) and what open-source libraries implement them?

### Takeaway
Cheap, category-agnostic motion is well supported at the shader / sine-wave / spring level in Godot and in Blender's classic physics, but Blender 5.2+ Geometry Nodes cloth/hair is experimental and ships without ready-made wind forces. No single open-source library covers all of wind, cloth, particles and springs generically.

### Cited findings
- Godot's official tutorial paints per-vertex sway strength with vertex colors and displaces `VERTEX` in `vertex()` with sine waves of `TIME` multiplied by that strength, using different phase factors per axis so axes do not move in sync — [Godot docs: Making trees](https://docs.godotengine.org/en/stable/tutorials/shaders/making_trees.html)
- Blender's official manual states the Wind force field gives a constant force in a single direction along the force object's local Z axis, and that Particles, Soft Bodies, Rigid Bodies and Cloth objects can all be affected by force fields — [Blender 5.3 Manual: Wind](https://docs.blender.org/manual/en/latest/physics/forces/force_fields/types/wind.html); [Blender 5.3 Manual: Force fields introduction](https://docs.blender.org/manual/en/latest/physics/forces/force_fields/introduction.html)
- Blender's Cloth modifier is a container for a Cloth Physics simulation, and the manual's example workflow simulates on a low-poly mesh then adds Subdivision Surface after the Cloth modifier to improve visual quality without raising simulation cost — [Blender 5.3 Manual: Cloth Modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/physics/cloth.html)
- Blender 5.2 introduced experimental Geometry Nodes-based Hair and Cloth Dynamics systems on an XPBD solver; the release notes warn the design is not locked and may change, and state there are no ready-to-use forces besides built-in gravity — custom forces must be built via Custom Force / Custom Effector effectors — [Blender 5.2 release notes: Physics](https://developer.blender.org/docs/release_notes/5.2/physics)
- Pymunk is an easy-to-use Pythonic 2D physics library built on Munk2D/Chipmunk2D, with a `DampedSpring` constraint (anchor points, rest length, stiffness, damping) — it is 2D rigid-body only, not a 3D cloth/particle solver — [Pymunk documentation](https://pymunk.org/pymunk.html); [Pymunk on GitHub](https://github.com/viblo/pymunk)
- Secondary guidance describes sine waves as the standard cheap driver for idle sway, breathing and rhythmic bobbing (character idle sway, gentle breathing, head bobbing), with per-state amplitude/frequency tuning — [Wayline: Breathing Life into Games](https://www.wayline.io/blog/procedural-animation-techniques)
- Secondary guidance describes vehicle idle as driver breathing (chest/shoulder rise-fall at ~12 breaths/minute, 0.3–0.5 s torso amplitude) plus micro hand movements, and bob as a locomotion-driven up-down/left-right cycle whose amplitude must be separated per speed state — [MoCap Online: Vehicle Animation for Games](https://mocaponline.com/blogs/mocap-news/vehicle-animation-games-guide); [MoCap Online: First-Person Animation](https://mocaponline.com/blogs/mocap-news/first-person-animation-guide)
- Procedural animation is defined in secondary sources as motion calculated at runtime by code rather than played back from a recorded clip, covering IK, physics-driven secondary motion (cap capes), ragdolls, look-at and constrained mechanisms (pistons, gears) — [Animworks: Procedural Animation in Games](https://anim.works/proceduralanimation); [Epic Developer Community: Procedural Animation with a Locomotor](https://dev.epicgames.com/community/learning/tutorials/EkxO/unreal-engine-procedural-animation-with-a-locomotor)

### Inferences
- A two-tier approach fits the evidence: GPU vertex-shader sine sway (Godot) for vegetation/foliage at runtime, and baked Blender physics (classic Cloth modifier + Wind force field, or 5.2+ XPBD nodes) for cloth/flags/hair exported as clips — the classic path is stable, the new node path is experimental and needs custom wind code.
- Idle breathing, bobbing and rocking reduce to the same primitive (phase-offset sine / damped spring on a pivot or shape key), so one parameterised "oscillator" implementation can serve humanoids, vehicles, props and creatures without a rig, provided a pivot or deformable region can be identified.
- Pymunk-style 2D springs are not a drop-in for 3D mesh animation; in a Blender/Godot pipeline springs are better implemented as drivers/constraints or shader offsets than via an external Python physics engine.

### Gaps
- No authoritative source found confirming the experimental status of Blender 5.3's Geometry Nodes cloth/hair (sources confirm 5.2 experimental; a secondary video transcript claims still experimental in 5.3) — verify in the 5.3 release notes before relying on it.
- No open-source, permissively licensed 3D spring/cloth/particle library specifically designed to drive arbitrary imported meshes in a Blender → Godot pipeline was confirmed; PyBullet was only surfaced as a robot-simulation Python binding, not as a mesh-animation tool.
- No source found quantifying when vertex-shader sway vs. simulated cloth is perceptually preferable for non-vegetation objects (e.g. banners on vehicles, antennae).

## Can vision-language models (open-source: Qwen-VL, LLaVA, InternVL, Molmo, etc.) label mesh parts / decide plausible motions from renders, and are there published pipelines doing VLM-guided part labeling or animation planning? What are the limits?

### Takeaway
Yes for planning and part selection, with strong caveats: published VLM-guided pipelines exist (ArtiMo for articulated animation, PartLock for part-level editing), but they lean on explicit kinematic priors (URDF) or geometric validation, and open VLMs still struggle specifically at part-level (not object-level) grounding.

### Cited findings
- ArtiMo is a zero-shot, agent-driven framework that combines LLMs/VLMs with explicit URDF kinematic constraints to plan causally coherent part motions, without model fine-tuning; it renders generated animations to compact keyframes/motion cues so the VLM can visually self-improve and correct errors, and ships a benchmark of 21 articulated object categories — [ArtiMo paper](https://arxiv.org/html/2608.20699v1); [ArtiMo project page](https://zou-2004.github.io/ArtiMo)
- ArtiMo states URDF specifies how parts can move but not how they should move for a given action (which part is manipulated, propagation, causal ordering), which is the gap VLMs are used to fill — [ArtiMo paper](https://arxiv.org/html/2608.20699v1)
- PartLock is a VLM-guided method for part-level mesh dragging: it builds a part-based proxy with PartField, selects the editable region through a three-stage VLM reasoning scheme plus geometric validation, then restricts optimisation to that region with hard constraints on non-editable vertices — [PartLock paper](https://www.mdpi.com/2076-3417/16/19/9705)
- Qwen2.5-VL (3B/7B/72B, with 32B added later) supports precise object localisation via bounding boxes or points, dynamic-resolution processing and long-video understanding; its technical report presents it as a general interactive visual agent without task-specific fine-tuning — [Qwen2.5-VL technical report](https://arxiv.org/html/2502.13923v1)
- Molmo (Ai2, Sept 2024; 1B/7B/72B) is described in secondary sources as fully open (weights, PixMo training data, code) under Apache-2.0, with a signature pointing capability — answering with 2D image coordinates rather than text only — [Edgepedia: Molmo](https://www.edgepedia.org/molmo); [Hivebook: Molmo](https://www.hivebook.wiki/wiki/molmo-ai2-s-fully-open-vision-language-models-with-pointing)
- A CVPR 2026 paper on few-shot pointing reports gains of up to 8.9 points (one-shot) and 16.4 points (three-shot) for pointing-capable MLLMs including Qwen2.5-VL and Molmo, implying base pointing is weak enough to need few-shot scaffolding — [Pointing at Parts (CVPR 2026)](https://openaccess.thecvf.com//content/CVPR2026/papers/Tsai_Pointing_at_Parts_Training-Free_Few-Shot_Grounding_in_Multimodal_LLMs_CVPR_2026_paper.pdf)
- A 2026 paper on part-level point grounding states existing models perform well on object-level grounding but still struggle with part-level targets on the PACO dataset, with text-pointing accuracy measured by whether the predicted point falls inside the ground-truth mask — [Enhancing Part-Level Point Grounding (arXiv 2606.29267)](https://arxiv.org/pdf/2606.29267v1)

### Inferences
- VLMs are credible as a planner/labeler layer (choose part, axis, direction, causal order, then verify by re-rendering), not as a direct mesh-deformation engine: both published pipelines pair VLM reasoning with a geometric/kinematic validator and a render-and-revise loop.
- Pointing-capable open models (Qwen2.5-VL, Molmo) are the plausible local candidates for "which pixels/vertices belong to the wheel/handle" because they output coordinates; a pipeline would still need to map 2D points back to mesh vertices via multi-view rendering.
- ArtiMo's zero-shot, no-fine-tuning design suggests a local RTX 6000 Ada could run a 7B–32B VLM agent, but its published setup assumes URDF/articulation structure that arbitrary generated meshes lack — so the labelling step, not the planning step, is the missing piece for category-agnostic use.

### Gaps
- No published pipeline was found that takes arbitrary (non-articulated, non-URDF) game meshes, labels parts from renders with an open VLM, and emits Godot/Blender animation clips end-to-end; ArtiMo requires articulated structure, PartLock is about dragging/editing, not animation.
- InternVL and LLaVA were not verified in extracted primary sources for part-level labelling or animation planning (only surfaced in secondary VLM surveys); their specific suitability, licences and VRAM fit for this task is unconfirmed.
- No quantitative limit data (hallucination rate, wrong-part rate on game assets, cost per asset) was found for any open VLM used this way; error behaviour must be assumed to require human or geometric validation.
- Whether Molmo 2/3 and Qwen3-VL improve part-level grounding over Qwen2.5-VL/Molmo-1 was not confirmed from primary sources (only secondary blog comparisons).

## What is motion retargeting / template motion libraries (e.g. Mixamo-style, open motion capture datasets, general motion priors) and can they transfer across object types?

### Takeaway
Retargeting and motion libraries are mature for humanoids and increasingly for quadrupeds/robots, but they transfer poorly across object types: humanoid motion priors do not map onto inanimate objects, and even human-to-quadruped transfer needs dynamics-aware optimisation.

### Cited findings
- Adobe's official Mixamo FAQ states Mixamo is free for anyone with an Adobe ID without a Creative Cloud subscription, and the automatic rigging system only works for humanoid characters — [Adobe Mixamo FAQ](https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html)
- AMASS unifies 15 optical marker-based mocap datasets into SMPL: 40 hours, 344 subjects, 11,265 motions, with per-frame shape, pose and soft-tissue parameters — [AMASS paper (ICCV 2019)](https://openaccess.thecvf.com/content_ICCV_2019/papers/Mahmood_AMASS_Archive_of_Motion_Capture_As_Surface_Shapes_ICCV_2019_paper.pdf)
- Secondary dataset listings describe AMASS as a custom research (non-commercial, attribution) licence requiring registration — the authoritative licence page was not extracted — [Awesome Human Activity Recognition: AMASS](https://leooo-huang.github.io/awesome-human-activity-recognition/datasets/skeleton/amass); [Robotics Center: AMASS](https://www.roboticscenter.ai/datasets/amass-motion-capture)
- The MeshRet/NKN line of work relies on the "Mixamo dataset" of unpaired motions for a dozen different characters because paired same-motion/different-morphology data is scarce, forcing unsupervised retargeting training — [Kinetix: Motion Retargeting](https://kinetix.tech/blog/motion-retargeting-building-better-training-data); [MeshRet paper](https://arxiv.org/html/2410.20986v1)
- MeshRet retargets skinned motion using dense mesh correspondences (semantically consistent sensors) and a dense mesh interaction field to preserve contact and avoid self-penetration across diverse target characters — [MeshRet paper](https://arxiv.org/html/2410.20986v1)
- X-Morph reports that repurposing human motion for non-humanoid legged robots (quadrupeds, hexapods) by direct retargeting often produces motions that are visually plausible yet physically inconsistent or hard to track under robot dynamics — [X-Morph paper](https://arxiv.org/html/2606.30290v1)
- MoReFlow demonstrates unsupervised flow-matching retargeting from human motion to a smaller humanoid (Booster T1) and a quadruped with manipulator (Spot), preserving style/semantics while adapting to morphology — [MoReFlow paper](https://arxiv.org/html/2509.25600v2)
- Spatio-temporal retargeting for quadruped robots uses a two-stage approach mapping source motion to robot-specific whole-body movements then refining timing for physical constraints, demonstrated on six motions across two quadrupeds — [Spatio-Temporal Motion Retargeting for Quadruped Robots](https://arxiv.org/html/2404.11557v2)

### Inferences
- Template motion libraries (Mixamo, AMASS) are a humanoid-only asset: they can animate bipedal characters with a compatible skeleton, but they give no usable motion for doors, wheels, flags, trees, vehicles or tools — those need procedural/parametric motion (previous section), not retargeted mocap.
- Even within animate categories, cross-morphology transfer degrades from "kinematic copy" (same skeleton family) to "optimisation against dynamics" (quadrupeds/robots); a category-agnostic pipeline should therefore treat retargeting as a humanoid-only fast path and fall back to procedural templates elsewhere.
- Because AMASS is research-licensed and Mixamo is a closed web service with humanoid-only rigging, neither is a clean open-source, offline, category-general foundation for a local Linux pipeline.

### Gaps
- No authoritative source confirming AMASS commercial terms was extracted; treat non-commercial/registration-gated status as secondary-sourced.
- No evidence found that learned "general motion priors" transfer from humanoid mocap to inanimate-object motion (e.g. hinge/wheel oscillation); papers found cover human→humanoid, human→quadruped and human→robot only.
- Open, permissively licensed, non-humanoid motion datasets (animals, props, mechanisms) suitable as template libraries were not identified.

## What pragmatic architecture patterns do existing game-asset pipelines use: per-category animation templates, data-driven clip definitions (JSON), human-in-the-loop approval, fallback to turntable? Any relevant open-source projects?

### Takeaway
The pragmatic pattern in the evidence is: author clips in the engine/DCC, gate them with human approval and measurable checks, and keep data-driven parameters separate from playback. Per-category 3D animation templates and JSON clip definitions for Godot were not confirmed as established open-source practice.

### Cited findings
- Godot's official docs state AnimationTree contains no animations of its own: clips are created/edited/imported in an AnimationPlayer, and AnimationTree controls playback and blending — separating clip authoring from runtime state logic — [Godot docs: Using AnimationTree](https://docs.godotengine.org/en/stable/tutorials/animation/animation_tree.html)
- Data-driven animation is described in secondary sources as using gameplay/engine data (movement speed, health, terrain, weapon type) to control animation behaviour and transitions rather than playing fixed sequences — [DaydreamSoft: Procedural and Data-Driven Animation](https://www.daydreamsoft.com/blog/procedural-and-data-driven-animation-the-future-of-dynamic-game-experiences); contrasted with procedural (runtime-computed) animation in [Epic: Procedural Animation with a Locomotor](https://dev.epicgames.com/community/learning/tutorials/EkxO/unreal-engine-procedural-animation-with-a-locomotor)
- The open-source trellis-asset-forge project uses an explicit human-approval gate in its pipeline: reference images → validated manifest → cost gate → generation → local GLB → topology inspection → human approval → gltfpack LODs → game export with provenance — [trellis-asset-forge on GitHub](https://github.com/Domogo/trellis-asset-forge)
- Secondary production guidance describes a sign-off workflow where geometry/UV/texture rows need human review, rejection uses reason codes routed to regenerate/repair, and signer's name/date/checklist version travel with the asset — [Meshy: What Does "Production-Ready" Mean](https://www.meshy.ai/topics/ai-3d-basics/what-does-production-ready-mean)
- A practice-led case study of AI-generated game assets (Meshy/Hunyuan vs human-authored Blender) found generated models still require post-generation labour (topology inspection, UV analysis, optimisation) to become engine-ready, supporting human-in-the-loop rather than fully automatic acceptance — [Prompted Props, Human Pipelines](https://ijhrsss.com/public/index.php/articles/380)
- Epic's RealityCapture turntable tutorial is a Python script generating a 360° loop of frames with editable camera, focal length, height, radius, up vector and frame count — a presentation/QA artefact, not an animation substitute — [Epic Developer Community: Turntable Animation Render](https://dev.epicgames.com/community/learning/tutorials/q4jY/realityscan-turntable-animation-render)

### Inferences
- A defensible architecture mirroring the evidence: (1) category templates as parameterised procedural generators (wind, idle, bob) emitting engine clips; (2) VLM/human approval on a rendered preview before export; (3) measurable gates (topology, clip loop, amplitude limits) before human review; (4) turntable only as a QA/preview fallback when no animation can be produced.
- Separating clip definition (AnimationPlayer / Blender action) from playback logic (AnimationTree / state machine) matches Godot's own architecture and lets a JSON sidecar hold parameters (speed, amplitude, part targets) without re-authoring clips.
- Human-in-the-loop is not optional decoration in the sources: every pipeline found that generates assets automatically inserts a human decision with a recorded reason, because automated checks do not judge plausibility of motion.

### Gaps
- No open-source project was confirmed implementing per-category 3D animation templates (e.g. a "vehicle idle / vegetation wind / door hinge" template library) for Blender or Godot; the only template format found was a 2D sprite-animation JSON (BornEngine), not 3D.
- No authoritative Godot/Blender source confirming JSON as a clip-definition interchange format for animations was found (After Effects JSON data-driven import surfaced instead); whether to define clips as JSON sidecars vs. native .blend/.tscn actions remains an unresearched design choice.
- No source found establishing "fallback to turntable" as an animation pipeline pattern; turntable evidence covers capture/presentation only, so treating it as an animation fallback is an inference, not a documented practice.
- No open-source end-to-end pipeline combining VLM labelling + procedural animation + Godot export was found (other agents may cover adjacent generation/rigging stacks).
