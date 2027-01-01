import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

import pipeline

spec = importlib.util.spec_from_file_location("pack_frames", pipeline.ROOT / "workers/pack_frames.py")
packer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packer)
preset_spec = importlib.util.spec_from_file_location("make_particle_preset", pipeline.ROOT / "workers/make_particle_preset.py")
preset_worker = importlib.util.module_from_spec(preset_spec)
preset_spec.loader.exec_module(preset_worker)
cutout_spec = importlib.util.spec_from_file_location("cutout", pipeline.ROOT / "workers/cutout.py")
cutout_worker = importlib.util.module_from_spec(cutout_spec)
cutout_spec.loader.exec_module(cutout_worker)
mesh_spec = importlib.util.spec_from_file_location("trellis_mesh", pipeline.ROOT / "workers/trellis_mesh.py")
mesh_worker = importlib.util.module_from_spec(mesh_spec)
mesh_spec.loader.exec_module(mesh_worker)


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.config = pipeline.read_json(pipeline.ROOT / "pipeline.json")
        self.catalog = pipeline.load_catalog(pipeline.ROOT / "assets")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def job(self, index=0):
        return pipeline.make_job(self.config, self.catalog, self.catalog["assets"][index], self.directory)

    def test_load_catalog_directory_form(self):
        catalog = pipeline.load_catalog(pipeline.ROOT / "assets")
        self.assertEqual(len(catalog["assets"]), 31)
        self.assertEqual(catalog["assets"][0]["id"], "cargo_ship")  # sorted by file name
        bad = self.directory / "bad"
        bad.mkdir()
        (bad / "wrong.json").write_text('{"id": "other", "kind": "image", "category": "x", "seed": 1, "prompt": "p"}')
        with self.assertRaises(ValueError):
            pipeline.load_catalog(bad)

    def test_read_jsonc_strips_comments_but_not_strings(self):
        path = self.directory / "commented.json"
        path.write_text('{\n  // a comment\n  "prompt": "see http://example.com // not a comment",\n'
                        '  /* block */ "id": "x", "seed": 1\n}')
        data = pipeline.read_jsonc(path)
        self.assertEqual(data["prompt"], "see http://example.com // not a comment")
        self.assertEqual(data["id"], "x")

    def test_init_scaffolds_loadable_project(self):
        target = self.directory / "game"
        self.assertEqual(pipeline.main(["init", "--path", str(target)]), 0)
        self.assertTrue((target / "asset-gen.json").is_file())
        catalog = pipeline.load_catalog(target / "assets")
        self.assertEqual([a["id"] for a in catalog["assets"]], ["example_prop"])
        pipeline.validate(pipeline.read_json(pipeline.ROOT / "pipeline.json"), catalog)
        with self.assertRaises(RuntimeError):
            pipeline.main(["init", "--path", str(target)])
        self.assertEqual(pipeline.main(["init", "--path", str(target), "--force"]), 0)

    def test_load_config_merges_partial_project_file_over_defaults(self):
        project = self.directory / "asset-gen.json"
        project.write_text('{"catalog": "assets", "output_dir": "out", "blender": {"frames": 12}}')
        config, catalog_path = pipeline.load_config(project)
        self.assertEqual(config["output_dir"], "out")
        self.assertEqual(config["blender"]["frames"], 12)
        self.assertEqual(config["blender"]["fps"], self.config["blender"]["fps"])  # inherited
        self.assertEqual(config["image"]["model"], self.config["image"]["model"])  # inherited
        self.assertEqual(catalog_path, self.directory / "assets")

    def test_load_config_discovers_project_file_by_walking_up(self):
        import os
        project = self.directory / "game" / "sub"
        project.mkdir(parents=True)
        (self.directory / "game" / "asset-gen.json").write_text('{"catalog": "assets", "output_dir": "out"}')
        old = os.getcwd()
        try:
            os.chdir(project)
            config, catalog_path = pipeline.load_config()
        finally:
            os.chdir(old)
        self.assertEqual(config["output_dir"], "out")
        self.assertEqual(catalog_path, self.directory / "game" / "assets")

    def test_animation_modes_route_stages(self):
        mesh = next(a for a in self.catalog["assets"] if a["kind"] == "mesh")
        self.assertEqual(pipeline.stages_for(mesh, "all"), ("reference", "mesh", "blender", "pack"))
        articulated = dict(mesh, animation="articulated")
        self.assertEqual(pipeline.stages_for(articulated, "all"),
                         ("reference", "mesh", "articulate", "blender", "pack"))
        rigged = dict(mesh, animation="rigged")
        self.assertEqual(pipeline.stages_for(rigged, "all"), ("reference", "mesh", "rig", "blender"))
        with self.assertRaises(ValueError):
            pipeline.stages_for(articulated, "rig")

    def test_animation_outputs_and_validation(self):
        mesh = next(a for a in self.catalog["assets"] if a["kind"] == "mesh")
        job = pipeline.make_job(self.config, self.catalog, dict(mesh, animation="articulated"), self.directory)
        self.assertEqual(job["animation"], "articulated")
        self.assertEqual([p.name for p in pipeline.outputs_for(job, "articulate")], ["articulation.json"])
        blender_outputs = pipeline.outputs_for(job, "blender")
        self.assertIn("articulated.glb", [p.name for p in blender_outputs])
        self.assertEqual([p.name for p in pipeline.outputs_for(job, "pack")],
                         ["articulated.png", "articulated.json"])
        bad = dict(mesh, animation="dancing")
        self.catalog["assets"].append(bad)
        with self.assertRaises(ValueError):
            pipeline.validate(self.config, self.catalog)

    def test_catalog_and_config_valid(self):
        pipeline.validate(self.config, self.catalog)

    def test_path_traversal_rejected(self):
        self.catalog["assets"][0]["id"] = "../../other"
        with self.assertRaises(ValueError):
            pipeline.validate(self.config, self.catalog)

    def test_duplicate_ids_rejected(self):
        self.catalog["assets"].append(copy.deepcopy(self.catalog["assets"][0]))
        with self.assertRaises(ValueError):
            pipeline.validate(self.config, self.catalog)

    def test_bad_animation_rejected(self):
        self.config["blender"]["clips"] = ["not_a_clip"]
        with self.assertRaises(ValueError):
            pipeline.validate(self.config, self.catalog)

    def test_invalid_dimensions_rejected(self):
        self.catalog["assets"][0]["width"] = 999
        with self.assertRaises(ValueError):
            pipeline.validate(self.config, self.catalog)

    def test_image_assets_never_go_to_trellis(self):
        asset = next(a for a in self.catalog["assets"] if a["kind"] == "image")
        self.assertEqual(pipeline.stages_for(asset, "all"), ("reference",))
        with self.assertRaises(ValueError):
            pipeline.stages_for(asset, "mesh")

    def test_particle_assets_use_cutout_and_preset_stages(self):
        asset = next(a for a in self.catalog["assets"] if a["kind"] == "particle")
        self.assertEqual(pipeline.stages_for(asset, "all"), ("reference", "cutout", "preset"))
        with self.assertRaises(ValueError):
            pipeline.stages_for(asset, "mesh")
        with self.assertRaises(ValueError):
            pipeline.stages_for(asset, "blender")

    def test_particle_job_merges_preset_defaults(self):
        asset = next(a for a in self.catalog["assets"] if a["id"] == "effect_smoke")
        job = pipeline.make_job(self.config, self.catalog, asset, self.directory)
        self.assertEqual(job["particle"]["preset"], "smoke")
        self.assertEqual(job["particle"]["amount"], 32)
        self.assertEqual(job["particle"]["lifetime"], 2.0)
        self.assertEqual(job["background_model"], "ZhengPeng7/BiRefNet")
        self.assertEqual([p.name for p in pipeline.outputs_for(job, "cutout")], ["texture.png"])
        self.assertEqual([p.name for p in pipeline.outputs_for(job, "preset")], ["particle.json"])

    def test_particle_validation_rejects_bad_blocks(self):
        asset = next(a for a in self.catalog["assets"] if a["kind"] == "particle")
        bad = copy.deepcopy(asset)
        del bad["particle"]
        self.catalog["assets"].append(bad)
        with self.assertRaises(ValueError):
            pipeline.validate(self.config, self.catalog)
        self.catalog["assets"].pop()
        bad = copy.deepcopy(asset)
        bad["particle"]["blending"] = "screen"
        self.catalog["assets"].append(bad)
        with self.assertRaises(ValueError):
            pipeline.validate(self.config, self.catalog)

    def test_cutout_fingerprint_tracks_reference_and_preset_tracks_config(self):
        asset = next(a for a in self.catalog["assets"] if a["id"] == "effect_smoke")
        job = pipeline.make_job(self.config, self.catalog, asset, self.directory)
        directory = Path(job["asset_dir"])
        directory.mkdir(parents=True)
        (directory / "reference.png").write_bytes(b"first")
        first = pipeline.fingerprint(job, "cutout")
        (directory / "reference.png").write_bytes(b"second")
        self.assertNotEqual(first, pipeline.fingerprint(job, "cutout"))
        (directory / "texture.png").write_bytes(b"texture")
        before = pipeline.fingerprint(job, "preset")
        job["particle"]["amount"] = 99
        self.assertNotEqual(before, pipeline.fingerprint(job, "preset"))

    def test_build_preset_requires_full_config_and_writes_contract(self):
        asset = next(a for a in self.catalog["assets"] if a["id"] == "effect_smoke")
        job = pipeline.make_job(self.config, self.catalog, asset, self.directory)
        preset = preset_worker.build_preset(job)
        self.assertEqual(preset["id"], "effect_smoke")
        self.assertEqual(preset["texture"], "texture.png")
        self.assertEqual(preset["amount"], 32)
        self.assertEqual(preset["scale_curve"][0], [0, 0.4])
        with self.assertRaises(ValueError):
            preset_worker.build_preset({"asset": {"id": "x"}, "particle": {}})

    def test_cutout_alpha_helpers(self):
        from PIL import Image

        source = Image.new("RGB", (4, 4), (200, 200, 200))
        mask = Image.new("L", (4, 4), 255)
        result = cutout_worker.apply_mask(source, mask)
        self.assertEqual(result.mode, "RGBA")
        self.assertAlmostEqual(cutout_worker.alpha_coverage(result.getchannel("A")), 1.0)
        with self.assertRaises(RuntimeError):
            cutout_worker.validate_alpha(result.getchannel("A"))
        empty = Image.new("L", (4, 4), 0)
        with self.assertRaises(RuntimeError):
            cutout_worker.validate_alpha(empty)

    def test_export_godot_relative_project_resolves_against_cwd(self):
        import os
        self.config["output_dir"] = str(self.directory / "assets")
        asset = next(a for a in self.catalog["assets"] if a["kind"] == "mesh")
        root = Path(self.config["output_dir"]) / asset["id"]
        root.mkdir(parents=True)
        (root / "model.glb").write_bytes(b"test")
        (root / "mesh_report.json").write_text("{}")
        work = self.directory / "game"
        work.mkdir()
        old = os.getcwd()
        try:
            os.chdir(work)
            pipeline.export_godot(self.config, [asset], "godot-preview")
        finally:
            os.chdir(old)
        self.assertTrue((work / "godot-preview" / "generated" / asset["id"] / "model.glb").is_file())

    def test_export_godot_particle_copies_texture_and_preset(self):
        self.config["output_dir"] = str(self.directory / "assets")
        asset = next(a for a in self.catalog["assets"] if a["id"] == "effect_smoke")
        root = Path(self.config["output_dir"]) / asset["id"]
        root.mkdir(parents=True)
        (root / "texture.png").write_bytes(b"texture")
        (root / "particle.json").write_text("{}")
        pipeline.export_godot(self.config, [asset], self.directory / "godot")
        self.assertTrue((self.directory / "godot" / "generated" / asset["id"] / "texture.png").is_file())
        self.assertTrue((self.directory / "godot" / "generated" / asset["id"] / "particle.json").is_file())
        exported = pipeline.read_json(self.directory / "godot" / "generated" / "catalog.json")
        self.assertEqual(exported[0]["resource"], f"res://generated/{asset['id']}/particle.json")

    def test_aircraft_requirements_only_in_aircraft_prompts(self):
        # Regression: the shared mesh_prompt used to append "Aircraft must
        # have symmetric wings ..." to every mesh, so FLUX fused a jet into
        # hangars, trees, rocks, and even the missile reference.
        aircraft = next(a for a in self.catalog["assets"] if a["category"] == "aircraft")
        self.assertIn("symmetric wings", pipeline.make_job(self.config, self.catalog, aircraft, self.directory)["prompt"])
        for asset in self.catalog["assets"]:
            if asset["kind"] == "mesh" and asset["category"] != "aircraft":
                prompt = pipeline.make_job(self.config, self.catalog, asset, self.directory)["prompt"]
                self.assertNotIn("symmetric wings", prompt, asset["id"])
                self.assertNotIn("retracted landing gear", prompt, asset["id"])
                self.assertIn("No aircraft", prompt, asset["id"])
            if asset["kind"] == "image":
                prompt = pipeline.make_job(self.config, self.catalog, asset, self.directory)["prompt"]
                self.assertNotIn("symmetric wings", prompt, asset["id"])

    def test_trellis_config_preserves_checkpoint_references_and_selects_birefnet(self):
        original = {"args": {"models": {"shape": "ckpts/shape", "external": "other/model/ckpts/ss"},
                             "rembg_model": {"name": "BiRefNet", "args": {"model_name": "briaai/RMBG-2.0"}}}}
        adjusted = mesh_worker.prepare_config(original, "microsoft/TRELLIS.2-4B", "ZhengPeng7/BiRefNet")
        self.assertEqual(adjusted["args"]["models"]["shape"], "microsoft/TRELLIS.2-4B/ckpts/shape")
        self.assertEqual(adjusted["args"]["models"]["external"], "other/model/ckpts/ss")
        self.assertEqual(adjusted["args"]["rembg_model"]["args"]["model_name"], "ZhengPeng7/BiRefNet")
        self.assertEqual(original["args"]["models"]["shape"], "ckpts/shape")

    def test_per_asset_lod_triangles_override(self):
        runway = next(a for a in self.catalog["assets"] if a["id"] == "runway")
        job = pipeline.make_job(self.config, self.catalog, runway, self.directory)
        self.assertEqual(job["blender"]["lod_triangles"], [12000, 6000, 3500])
        other = next(a for a in self.catalog["assets"] if a["id"] == "hangar")
        self.assertEqual(pipeline.make_job(self.config, self.catalog, other, self.directory)["blender"]["lod_triangles"],
                         self.config["blender"]["lod_triangles"])
        bad = copy.deepcopy(runway)
        bad["lod_triangles"] = [6000, 12000]
        self.catalog["assets"].append(bad)
        with self.assertRaises(ValueError):
            pipeline.validate(self.config, self.catalog)

    def test_image_model_cached_uses_hf_home(self):
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"HF_HOME": str(self.directory)}):
            self.assertFalse(pipeline.image_model_cached(self.config))
            cache = self.directory / "hub" / ("models--" + self.config["image"]["model"].replace("/", "--"))
            cache.mkdir(parents=True)
            self.assertTrue(pipeline.image_model_cached(self.config))

    def test_venv_interpreter_symlink_preserved(self):
        link = self.directory / "python"
        link.symlink_to("/usr/bin/python3")
        self.assertEqual(pipeline.executable(str(link)), str(link))

    def test_render_settings_do_not_invalidate_reference(self):
        job = self.job()
        before = pipeline.fingerprint(job, "reference")
        job["blender"]["frames"] += 1
        self.assertEqual(before, pipeline.fingerprint(job, "reference"))

    def test_changed_reference_invalidates_mesh(self):
        job = self.job()
        directory = Path(job["asset_dir"])
        directory.mkdir()
        source = directory / "reference.png"
        source.write_bytes(b"first")
        first = pipeline.fingerprint(job, "mesh")
        source.write_bytes(b"second")
        self.assertNotEqual(first, pipeline.fingerprint(job, "mesh"))

    def test_imported_reference_is_cached_and_corruption_detected(self):
        job = self.job()
        source = self.directory / "approved.png"
        source.write_bytes(b"reference fixture")
        pipeline.execute(self.config, job, "reference", source=source)
        self.assertTrue(pipeline.reusable(job, "reference"))
        (Path(job["asset_dir"]) / "reference.png").write_bytes(b"corrupt")
        self.assertFalse(pipeline.reusable(job, "reference"))

    def test_failed_stage_has_no_success_marker(self):
        job = self.job()
        self.config["runtimes"]["image_python"] = str(self.directory / "missing_python")
        with self.assertRaises(RuntimeError):
            pipeline.execute(self.config, job, "reference")
        self.assertFalse((Path(job["asset_dir"]) / "stages/reference.json").exists())

    def test_dry_run_does_not_create_outputs(self):
        job = self.job()
        pipeline.execute(self.config, job, "reference", dry_run=True)
        self.assertFalse(Path(job["asset_dir"]).exists())

    def test_ground_props_only_render_turntable(self):
        job = self.job(5)
        output = pipeline.outputs_for(job, "pack")
        self.assertEqual([p.name for p in output], ["turntable.png", "turntable.json"])

    def test_pack_exact_frames_and_preserve_rgba(self):
        from PIL import Image
        frames = self.directory / "idle"
        frames.mkdir()
        for frame in range(1, 4):
            Image.new("RGBA", (8, 8), (frame * 40, 50, 60, 100)).save(frames / f"{frame:04d}.png")
        output = self.directory / "sheets"
        packer.pack(frames, output, 3, 24)
        meta = json.loads((output / "idle.json").read_text())
        self.assertEqual(len(meta["frames"]), 3)
        with Image.open(output / "idle.png") as atlas:
            self.assertEqual(atlas.size, (16, 16))
            self.assertEqual(atlas.getpixel((0, 0)), (40, 50, 60, 100))
            self.assertEqual(atlas.getpixel((9, 9))[3], 0)

    def test_incomplete_sequence_rejected(self):
        from PIL import Image
        frames = self.directory / "idle"
        frames.mkdir()
        Image.new("RGBA", (8, 8)).save(frames / "0001.png")
        with self.assertRaises(ValueError):
            packer.pack(frames, self.directory / "sheets", 3, 24)

    def test_export_godot_subset_preserves_catalog(self):
        self.config["output_dir"] = str(self.directory / "assets")
        assets = [a for a in self.catalog["assets"] if a["kind"] == "mesh"][:2]
        for asset in assets:
            root = Path(self.config["output_dir"]) / asset["id"]
            root.mkdir(parents=True)
            (root / "model.glb").write_bytes(b"test")
            (root / "mesh_report.json").write_text("{}")
            pipeline.export_godot(self.config, [asset], self.directory / "godot")
        exported = pipeline.read_json(self.directory / "godot/generated/catalog.json")
        self.assertEqual(len(exported), 2)


if __name__ == "__main__":
    unittest.main()
