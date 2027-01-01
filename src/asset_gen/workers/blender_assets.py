"""Run with Blender --background --python ... -- --job job.json.

Build mobile LODs, rigid flight clips, and consistently framed RGBA sequences.
TRELLIS produces static geometry: no semantic part separation is claimed here.
"""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Vector


def select(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[-1]


def triangles(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def apply_modifier(obj, modifier):
    select([obj])
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def limit_triangles(obj, budget):
    triangulate = obj.modifiers.new("Triangulate", "TRIANGULATE")
    apply_modifier(obj, triangulate)
    previous = None
    for _ in range(4):
        count = triangles(obj)
        if count <= budget:
            break
        if count == previous:
            # Decimation has stalled (e.g. sheet-like TRELLIS meshes floor
            # out above the budget); further passes cannot help.
            break
        previous = count
        decimate = obj.modifiers.new("MobileBudget", "DECIMATE")
        decimate.ratio = min(0.99, budget / count * 0.98)
        decimate.use_collapse_triangulate = True
        apply_modifier(obj, decimate)
    count = triangles(obj)
    if not 0 < count <= budget:
        raise RuntimeError(f"Could not meet triangle budget: {count} vs {budget}")
    return count


def material(name, color, metallic=0.0):
    value = bpy.data.materials.new(name)
    value.use_nodes = True
    shader = value.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = 0.45
    return value


def demo_geometry():
    """Procedural test fixture only, never presented as an AI-generated jet."""
    gray = material("Test titanium", (0.22, 0.28, 0.34), 0.6)
    canopy = material("Test canopy", (0.025, 0.08, 0.13), 0.4)
    meshes = []
    for name, location, scale, mat in [
        ("Fuselage", (0, 0, 0), (0.30, 1.9, 0.28), gray),
        ("Canopy", (0, 0.65, 0.23), (0.22, 0.55, 0.18), canopy),
    ]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, location=location)
        obj = bpy.context.object
        obj.name, obj.scale = name, scale
        obj.data.materials.append(mat)
        meshes.append(obj)
    vertices = [(-2, -0.7, 0), (-0.25, 0.7, 0), (0.25, 0.7, 0),
                (2, -0.7, 0), (0.3, -0.5, 0), (-0.3, -0.5, 0),
                (-0.85, -1.55, 0.1), (0, -0.95, 0.1), (0.85, -1.55, 0.1),
                (0, -1.6, 0.1), (0, -1.1, 0.9), (0, -0.8, 0.15)]
    mesh = bpy.data.meshes.new("Test wings mesh")
    mesh.from_pydata(vertices, [], [(0, 1, 5), (2, 3, 4), (6, 7, 8), (9, 10, 11)])
    mesh.materials.append(gray)
    obj = bpy.data.objects.new("Test wings", mesh)
    bpy.context.collection.objects.link(obj)
    thickness = obj.modifiers.new("Thickness", "SOLIDIFY")
    thickness.thickness = 0.045
    apply_modifier(obj, thickness)
    meshes.append(obj)
    return meshes


def prepare_mesh(job, source="raw.glb"):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    if job.get("demo"):
        meshes = demo_geometry()
    else:
        bpy.ops.import_scene.gltf(filepath=str(Path(job["asset_dir"]) / source))
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("Input GLB has no mesh objects")
    for obj in meshes:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        obj.animation_data_clear()
    for obj in list(bpy.context.scene.objects):
        if obj not in meshes:
            bpy.data.objects.remove(obj, do_unlink=True)
    select(meshes)
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = "Visual"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.rotation_euler = [math.radians(v) for v in job["asset"].get("rotation_deg", [0, 0, 0])]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    # Explicit orientation correction is per asset; reconstruction has no semantic axes.
    points = [Vector(v) for v in obj.bound_box]
    low = Vector([min(p[i] for p in points) for i in range(3)])
    high = Vector([max(p[i] for p in points) for i in range(3)])
    extent = max(high - low)
    if extent <= 1e-8:
        raise RuntimeError("Degenerate zero-sized mesh")
    center = (low + high) / 2
    if job["asset"]["category"] == "scenery":
        center.z = low.z
    factor = job["asset"]["size_m"] / extent
    for vertex in obj.data.vertices:
        vertex.co = (vertex.co - center) * factor
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    for image in bpy.data.images:
        if image.type != "IMAGE" or not image.has_data:
            continue
        maximum = max(image.size)
        limit = job["blender"]["texture_size"]
        if maximum > limit:
            ratio = limit / maximum
            image.scale(max(1, round(image.size[0] * ratio)), max(1, round(image.size[1] * ratio)))
    root = bpy.data.objects.new("FlightMotion", None)
    bpy.context.collection.objects.link(root)
    obj.parent = root
    return root, obj


def export_glb(path, objects, animated=False):
    select(objects)
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True,
        export_yup=True, export_apply=True,
        export_animations=animated, export_animation_mode="ACTIVE_ACTIONS",
        export_force_sampling=True, export_frame_range=True,
        export_image_format="AUTO", export_materials="EXPORT",
        export_cameras=False, export_lights=False,
    )


def prepare_rigged(job):
    """Import a UniRig rigged.glb without joining or decimation (skin weights
    must survive). Size/rotation are applied on a parent root; the GLB
    exporter bakes them with export_apply."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.gltf(filepath=str(Path(job["asset_dir"]) / "rigged.glb"))
    objects = list(bpy.context.scene.objects)
    if not objects:
        raise RuntimeError("rigged.glb has no objects")
    points = []
    for obj in objects:
        if obj.type == "MESH":
            points += [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    if not points:
        raise RuntimeError("rigged.glb has no mesh objects")
    low = Vector([min(p[i] for p in points) for i in range(3)])
    high = Vector([max(p[i] for p in points) for i in range(3)])
    extent = max(high - low)
    if extent <= 1e-8:
        raise RuntimeError("Degenerate zero-sized rigged mesh")
    root = bpy.data.objects.new("RigRoot", None)
    bpy.context.collection.objects.link(root)
    for obj in objects:
        obj.parent = root
        obj.matrix_parent_inverse = root.matrix_world.inverted()
    root.location = -(low + high) / 2
    root.scale = tuple(job["asset"]["size_m"] / extent for _ in range(3))
    root.rotation_euler = [math.radians(v) for v in job["asset"].get("rotation_deg", [0, 0, 0])]
    return root, objects


def prepare_articulated(job):
    """Import Particulate part meshes, scale them, and parent each part to
    an empty at its joint pivot. Returns (root, [(empty, part_dict), ...])."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    report = json.loads((Path(job["asset_dir"]) / "articulation.json").read_text())
    imported = []
    for part in report["parts"]:
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.wm_obj(filepath=str(Path(job["asset_dir"]) / "articulate" / "eval" / part["mesh"]))
        new = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
        if not new:
            raise RuntimeError(f"Part {part['mesh']} imported no mesh")
        imported.append((new[0], part))
    points = []
    for obj, _ in imported:
        points += [Vector(corner) for corner in obj.bound_box]
    low = Vector([min(p[i] for p in points) for i in range(3)])
    high = Vector([max(p[i] for p in points) for i in range(3)])
    extent = max(high - low)
    if extent <= 1e-8:
        raise RuntimeError("Degenerate zero-sized articulated mesh")
    center = (low + high) / 2
    factor = job["asset"]["size_m"] / extent
    root = bpy.data.objects.new("ArticulationRoot", None)
    bpy.context.collection.objects.link(root)
    pivots = []
    for obj, part in imported:
        obj.name = f"Part_{part['id']}"
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        obj.rotation_euler = [math.radians(v) for v in job["asset"].get("rotation_deg", [0, 0, 0])]
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        for vertex in obj.data.vertices:
            vertex.co = (vertex.co - center) * factor
        obj.data.update()
        pivot = Vector(part.get("pivot", [0, 0, 0]))
        empty = bpy.data.objects.new(f"Joint_{part['id']}", None)
        empty.location = (pivot - center) * factor
        bpy.context.collection.objects.link(empty)
        empty.parent = root
        obj.parent = empty
        obj.matrix_parent_inverse = empty.matrix_world.inverted()
        pivots.append((empty, part))
    return root, pivots


def animate_articulated(pivots, settings):
    """Move every movable joint through its range once per clip."""
    frames = settings["frames"]
    from mathutils import Quaternion

    base_locations = {empty: empty.location.copy() for empty, _ in pivots}
    for empty, _ in pivots:
        empty.animation_data_clear()
        empty.rotation_mode = "QUATERNION"
    for frame in range(1, frames + 2):
        t = (frame - 1) / frames
        swing = math.sin(math.pi * t)  # 0 -> 1 -> 0 across the clip
        for empty, part in pivots:
            joint_type = part.get("type", "fixed")
            low, high = part.get("range", [0.0, 0.0])
            if joint_type == "revolute":
                angle = math.radians(low + (high - low) * swing)
                empty.rotation_quaternion = Quaternion(Vector(part.get("axis", [0, 0, 1])), angle)
                empty.keyframe_insert(data_path="rotation_quaternion", frame=frame)
            elif joint_type == "prismatic":
                offset = low + (high - low) * swing
                empty.location = base_locations[empty] + Vector(part.get("axis", [0, 0, 1])) * offset
                empty.keyframe_insert(data_path="location", frame=frame)
    bpy.context.scene.frame_set(1)


def setup_render(job):
    settings = job["blender"]
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = settings["samples"]
    scene.cycles.use_denoising = False
    scene.cycles.device = settings.get("render_device", "CPU")
    if scene.cycles.device == "GPU":
        preferences = bpy.context.preferences.addons["cycles"].preferences
        preferences.compute_device_type = "CUDA"
        preferences.get_devices()
        for device in preferences.devices:
            device.use = device.type == "CUDA"
        if not any(d.use and d.type == "CUDA" for d in preferences.devices):
            raise RuntimeError("No Blender CUDA device available; set render_device to CPU")
    scene.render.resolution_x = scene.render.resolution_y = settings["frame_size"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = True
    scene.render.fps = settings["fps"]
    scene.world = bpy.data.worlds.new("Neutral studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.4, 0.45, 0.55, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.65
    size = job["asset"]["size_m"]
    target = Vector((0, 0, size * 0.2 if job["asset"]["category"] == "scenery" else 0))
    azimuth = math.radians(settings["camera_azimuth_deg"])
    elevation = math.radians(settings["camera_elevation_deg"])
    bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.name = "PreviewCamera"
    camera.location = target + Vector((math.cos(azimuth) * math.cos(elevation),
                                       math.sin(azimuth) * math.cos(elevation),
                                       math.sin(elevation))) * size * 2.5
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    # Fixed for every frame and clip, with margin for rotating geometry.
    camera.data.ortho_scale = size * 1.8
    camera.data.clip_end = size * 10
    scene.camera = camera
    for name, offset, power, light_size in [
        ("Key", (1.5, 1, 2), 120, 1.6),
        ("Fill", (-1.5, 0.5, 0.7), 50, 1.8),
        ("Rim", (0, -1.5, 1.2), 90, 1.0),
    ]:
        bpy.ops.object.light_add(type="AREA", location=target + Vector(offset) * size)
        light = bpy.context.object
        light.name = name
        light.data.energy = power * size * size
        light.data.shape = "DISK"
        light.data.size = light_size * size
        light.rotation_euler = (target - light.location).to_track_quat("-Z", "Y").to_euler()


def animate(root, clip, settings, size):
    root.animation_data_clear()
    frames = settings["frames"]
    # A duplicate endpoint closes a loop; PNG export omits that duplicate frame.
    for frame in range(1, frames + 2):
        t = (frame - 1) / frames
        phase = t * 2 * math.pi
        root.location = (0, 0, 0)
        root.rotation_euler = (0, 0, 0)
        if clip == "idle":
            root.location.z = math.sin(phase) * size * 0.004
            root.rotation_euler.x = math.sin(phase) * math.radians(1)
        elif clip in ("bank_left", "bank_right"):
            root.rotation_euler.y = math.sin(math.pi * t) ** 2 * math.radians(-30 if clip == "bank_left" else 30)
        elif clip == "pitch_up":
            root.rotation_euler.x = math.sin(math.pi * t) ** 2 * math.radians(18)
        elif clip == "turntable":
            root.rotation_euler.z = phase
        else:
            raise ValueError(clip)
        root.keyframe_insert(data_path="location", frame=frame)
        root.keyframe_insert(data_path="rotation_euler", frame=frame)
    root.animation_data.action.name = clip
    bpy.context.scene.frame_set(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    job = json.loads(args.job.read_text())
    output = Path(job["asset_dir"])
    output.mkdir(parents=True, exist_ok=True)
    animation = job.get("animation", "whole_object")
    if animation == "rigged":
        root, objects = prepare_rigged(job)
        export_glb(output / "model.glb", objects)
        bpy.ops.wm.save_as_mainfile(filepath=str(output / "master.blend"))
        (output / "mesh_report.json").write_text(json.dumps({
            "id": job["asset"]["id"], "max_extent_m": job["asset"]["size_m"],
            "clips": [], "animation_type": "rigged (UniRig); no motion clips yet",
        }, indent=2) + "\n")
        print("ASSET_EXPORT_COMPLETE", output)
        return
    if animation == "articulated":
        root, pivots = prepare_articulated(job)
        objects = [root] + [o for pair in pivots for o in pair]
        setup_render(job)
        scene = bpy.context.scene
        scene.frame_start = 1
        scene.frame_end = job["blender"]["frames"] + 1
        export_glb(output / "model.glb", objects)
        animate_articulated(pivots, job["blender"])
        (output / "animations").mkdir(exist_ok=True)
        export_glb(output / "animations" / "articulated.glb", objects, animated=True)
        frame_directory = output / "frames" / "articulated"
        frame_directory.mkdir(parents=True, exist_ok=True)
        for frame in range(1, job["blender"]["frames"] + 1):
            scene.frame_set(frame)
            scene.render.filepath = str(frame_directory / f"{frame:04d}.png")
            bpy.ops.render.render(write_still=True)
        scene.frame_set(1)
        bpy.ops.wm.save_as_mainfile(filepath=str(output / "master.blend"))
        (output / "mesh_report.json").write_text(json.dumps({
            "id": job["asset"]["id"], "max_extent_m": job["asset"]["size_m"],
            "clips": ["articulated"], "frames_per_clip": job["blender"]["frames"],
            "fps": job["blender"]["fps"], "animation_type": "articulated (Particulate joints)",
        }, indent=2) + "\n")
        print("ASSET_EXPORT_COMPLETE", output)
        return
    root, mesh = prepare_mesh(job)
    original_triangles = triangles(mesh)
    settings = job["blender"]
    lods = []
    limit_triangles(mesh, settings["lod_triangles"][0])
    # Preserve LOD0 and independently simplify copies for lower LODs.
    for i, budget in enumerate(settings["lod_triangles"]):
        current = mesh
        if i:
            current = mesh.copy()
            current.data = mesh.data.copy()
            bpy.context.collection.objects.link(current)
            current.parent = root
            limit_triangles(current, budget)
        path = output / ("model.glb" if i == 0 else f"lod_{i}.glb")
        export_glb(path, [current, root])
        lods.append({"file": path.name, "triangles": triangles(current), "budget": budget})
        if i:
            bpy.data.objects.remove(current, do_unlink=True)
    setup_render(job)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = settings["frames"] + 1
    clips = settings["clips"] if job["asset"]["category"] == "aircraft" else ["turntable"]
    animation_directory = output / "animations"
    animation_directory.mkdir(exist_ok=True)
    for clip in clips:
        animate(root, clip, settings, job["asset"]["size_m"])
        export_glb(animation_directory / f"{clip}.glb", [mesh, root], animated=True)
        frame_directory = output / "frames" / clip
        frame_directory.mkdir(parents=True, exist_ok=True)
        for stale in frame_directory.glob("*.png"):
            stale.unlink()
        for frame in range(1, settings["frames"] + 1):
            scene.frame_set(frame)
            scene.render.filepath = str(frame_directory / f"{frame:04d}.png")
            bpy.ops.render.render(write_still=True)
    # Keep every named clip in the editable .blend as separate muted NLA tracks.
    root.animation_data.action = None
    for clip in clips:
        action = bpy.data.actions.get(clip)
        if action is not None:
            action.use_fake_user = True
            track = root.animation_data.nla_tracks.new()
            track.name = clip
            track.strips.new(clip, 1, action)
            track.mute = True
    root.location = (0, 0, 0)
    root.rotation_euler = (0, 0, 0)
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / "master.blend"))
    report = {
        "id": job["asset"]["id"], "procedural_test_fixture": job.get("demo", False),
        "original_triangles": original_triangles, "lods": lods,
        "max_extent_m": job["asset"]["size_m"], "godot_forward": "-Z (after GLB export)",
        "orientation_requires_review": not job.get("demo", False),
        "clips": clips, "frames_per_clip": settings["frames"], "fps": settings["fps"],
        "animation_type": "rigid whole-object transforms; no semantic part rigging",
        "texture_limit": settings["texture_size"],
    }
    (output / "mesh_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print("ASSET_EXPORT_COMPLETE", output)


if __name__ == "__main__":
    main()
