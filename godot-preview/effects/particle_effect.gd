class_name ParticleEffect
extends Node3D
## Build a GPUParticles3D from a pipeline-exported particle.json preset.
## Usage: add_child(ParticleEffect.from_preset("res://generated/effect_smoke/particle.json"))


static func from_preset(preset_path: String) -> ParticleEffect:
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(preset_path))
	var root := ParticleEffect.new()
	root.name = str(data.get("id", "ParticleEffect"))
	var particles := GPUParticles3D.new()
	particles.amount = int(data["amount"])
	particles.lifetime = float(data["lifetime"])
	particles.one_shot = bool(data["one_shot"])
	particles.explosiveness = float(data["explosiveness"])
	particles.custom_aabb = AABB(Vector3(-10, -10, -10), Vector3(20, 20, 20))

	var process := ParticleProcessMaterial.new()
	if str(data.get("emission_shape", "sphere")) == "sphere":
		process.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
		process.emission_sphere_radius = float(data.get("emission_radius", 0.3))
	var direction: Array = data["direction"]
	process.direction = Vector3(float(direction[0]), float(direction[1]), float(direction[2]))
	process.spread = float(data["spread"])
	var velocity: Array = data["velocity"]
	process.initial_velocity_min = float(velocity[0])
	process.initial_velocity_max = float(velocity[1])
	var gravity: Array = data["gravity"]
	process.gravity = Vector3(float(gravity[0]), float(gravity[1]), float(gravity[2]))
	var damping: Array = data["damping"]
	process.damping_min = float(damping[0])
	process.damping_max = float(damping[1])
	var angle_range: Array = data["angle_range"]
	process.angle_min = float(angle_range[0])
	process.angle_max = float(angle_range[1])
	process.scale_curve = _curve_texture(data["scale_curve"])
	process.color_ramp = _opacity_texture(data["opacity_curve"])
	particles.process_material = process

	var quad := QuadMesh.new()
	var quad_size := float(data["quad_size"])
	quad.size = Vector2(quad_size, quad_size)
	var material := StandardMaterial3D.new()
	material.albedo_texture = load(preset_path.get_base_dir() + "/" + str(data.get("texture", "texture.png")))
	material.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.vertex_color_use_as_albedo = true
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	if str(data.get("blending", "alpha")) == "additive":
		material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	quad.material = material
	particles.draw_pass_1 = quad
	root.add_child(particles)
	return root


static func _curve_texture(points: Array) -> CurveTexture:
	var curve := Curve.new()
	for point in points:
		curve.add_point(Vector2(float(point[0]), float(point[1])))
	var texture := CurveTexture.new()
	texture.curve = curve
	return texture


static func _opacity_texture(points: Array) -> GradientTexture1D:
	var gradient := Gradient.new()
	gradient.offsets = PackedFloat32Array([float(p[0]) for p in points])
	gradient.colors = PackedColorArray([Color(1, 1, 1, float(p[1])) for p in points])
	var texture := GradientTexture1D.new()
	texture.gradient = gradient
	return texture
