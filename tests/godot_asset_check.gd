extends SceneTree
## Run with --headless --path godot-preview --script ../tests/godot_asset_check.gd -- player_jet


func _init() -> void:
	call_deferred("check_assets")


func fail(message: String) -> void:
	push_error(message)
	quit(1)


func check_assets() -> void:
	var arguments := OS.get_cmdline_user_args()
	var asset_id := "player_jet" if arguments.is_empty() else arguments[0]
	var base: String = "res://generated/" + asset_id
	var report_path: String = base + "/mesh_report.json"
	if not FileAccess.file_exists(report_path):
		fail("Missing mesh report: " + report_path)
		return
	var report = JSON.parse_string(FileAccess.get_file_as_string(report_path))
	var paths: Array[String] = [base + "/model.glb"]
	for clip in report["clips"]:
		paths.append(base + "/animations/" + str(clip) + ".glb")
	for path in paths:
		var packed := load(path) as PackedScene
		if packed == null:
			fail("Could not load " + path)
			return
		var instance := packed.instantiate()
		root.add_child(instance)
		await process_frame
		var mesh_nodes := instance.find_children("*", "MeshInstance3D", true, false)
		if mesh_nodes.is_empty():
			fail("No visible mesh in " + path)
			return
		if path.contains("/animations/"):
			var animated := false
			for node in instance.find_children("*", "AnimationPlayer", true, false):
				var player := node as AnimationPlayer
				for animation_name in player.get_animation_list():
					if animation_name != "RESET":
						player.play(animation_name)
						player.advance(0.25)
						animated = true
						break
			if not animated:
				fail("No playable animation in " + path)
				return
		instance.queue_free()
		await process_frame
	print("GODOT_ASSET_CHECK_PASSED ", asset_id, " scenes=", paths.size())
	quit(0)
