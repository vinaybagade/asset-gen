extends Node3D
## Arrows: assets, Space: next clip, R: orbit. This is a preview, not flight physics.
var entries: Array = []
var asset_index := 0
var clip_index := -1
var clips := ["idle", "bank_left", "bank_right", "pitch_up", "turntable"]
var visual: Node3D
var camera: Camera3D
var label: Label
var orbit := 0.0
var orbiting := false
var extent := 15.0


func _ready() -> void:
	var environment := WorldEnvironment.new()
	var settings := Environment.new()
	var sky_material := ProceduralSkyMaterial.new()
	var sky := Sky.new()
	sky.sky_material = sky_material
	settings.sky = sky
	settings.background_mode = Environment.BG_SKY
	settings.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.environment = settings
	add_child(environment)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-45, -35, 0)
	sun.light_energy = 1.4
	add_child(sun)
	camera = Camera3D.new()
	add_child(camera)
	camera.current = true
	var canvas := CanvasLayer.new()
	add_child(canvas)
	label = Label.new()
	label.position = Vector2(20, 20)
	canvas.add_child(label)
	if FileAccess.file_exists("res://generated/catalog.json"):
		var catalog = JSON.parse_string(FileAccess.get_file_as_string("res://generated/catalog.json"))
		if catalog is Array:
			for entry in catalog:
				if entry.get("kind") == "mesh":
					entries.append(entry)
	show_asset()


func show_asset() -> void:
	if visual != null:
		remove_child(visual)
		visual.queue_free()
	if entries.is_empty():
		label.text = "No models yet. Run pipeline.py export-godot --asset player_jet."
		return
	var entry: Dictionary = entries[asset_index]
	var resource: String = entry["resource"]
	var clip_name := "static"
	if clip_index >= 0:
		var candidate: String = resource.get_base_dir() + "/animations/" + str(clips[clip_index]) + ".glb"
		if ResourceLoader.exists(candidate):
			resource = candidate
			clip_name = clips[clip_index]
	if not ResourceLoader.exists(resource):
		label.text = "Model needs importing. Reopen the Godot editor: " + resource
		return
	var scene := load(resource) as PackedScene
	if scene == null:
		label.text = "Could not load: " + resource
		return
	visual = scene.instantiate() as Node3D
	add_child(visual)
	var report_path := resource.get_base_dir()
	if clip_index >= 0 and clip_name != "static":
		report_path = report_path.get_base_dir()
	report_path += "/mesh_report.json"
	if FileAccess.file_exists(report_path):
		var report = JSON.parse_string(FileAccess.get_file_as_string(report_path))
		if report is Dictionary:
			extent = float(report.get("max_extent_m", 15.0))
	for node in visual.find_children("*", "AnimationPlayer", true, false):
		var player := node as AnimationPlayer
		for animation_name in player.get_animation_list():
			if animation_name != "RESET":
				player.get_animation(animation_name).loop_mode = Animation.LOOP_LINEAR
				player.play(animation_name)
				break
	label.text = "%s | %s\nArrows: asset   Space: animation   R: orbit" % [entry["id"], clip_name]
	update_camera()


func update_camera() -> void:
	camera.position = Vector3(sin(orbit) * extent * 1.6, extent * 0.65, cos(orbit) * extent * 1.6)
	camera.far = maxf(500.0, extent * 10.0)
	camera.look_at(Vector3(0, extent * 0.10, 0))


func _process(delta: float) -> void:
	if orbiting:
		orbit += delta * 0.4
		update_camera()


func _unhandled_key_input(event: InputEvent) -> void:
	var key_event := event as InputEventKey
	if key_event == null or not key_event.pressed or key_event.echo:
		return
	if key_event.keycode == KEY_R:
		orbiting = not orbiting
	if entries.is_empty():
		return
	if key_event.keycode == KEY_RIGHT:
		asset_index = (asset_index + 1) % entries.size()
		clip_index = -1
		show_asset()
	elif key_event.keycode == KEY_LEFT:
		asset_index = posmod(asset_index - 1, entries.size())
		clip_index = -1
		show_asset()
	elif key_event.keycode == KEY_SPACE:
		clip_index += 1
		if clip_index >= clips.size():
			clip_index = -1
		show_asset()
