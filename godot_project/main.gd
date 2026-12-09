extends Node
## V3 Playable Godot 4.7 HD-2D Scene — "Twilight Lantern Bridge Harbor"
## Incorporates proven knowledge-base shaders:
##  - Strict Opaque Z-buffer (Hero ALWAYS stands ON bridge deck, walks cleanly THROUGH stone archway!)
##  - Q_fixed filmic 3-band lighting + post-lit Hero Contact Shadow & Swinging Street-Lantern Cast Shadow
##  - Z-locked Glassy Mirror Water Reflections (adapted from puddle_reflection.gdshader + GDQuest water_2D.gdshader)
##  - Airborne Volumetric Street Lantern Cones + Crescent Moon God-Rays (adapted from volumetric_light_shaft.gdshader)
##  - Domain-Warped 3D Drifting Alpine Valley & River Mist (adapted from GDQuest clouds2D.gdshader)

const NATIVE_W := 1920
const NATIVE_H := 1080
const CAM_FOV := 38.0
const CAM_BASE_Z := 10.0

const LAYER_SPECS := [
	{"name": "L0_sky_mountains", "z": -5.2, "haze": 0.22, "sway": 0.0, "frame": Color(0.32, 0.62, 1.0)},
	{"name": "L1_harbor_village", "z": -2.2, "haze": 0.14, "sway": 0.0, "frame": Color(0.28, 0.85, 1.0)},
	{"name": "L2_stone_bridge", "z": 0.0, "haze": 0.0, "sway": 0.0, "frame": Color(1.0, 0.78, 0.30)},
	{"name": "L3_near_props", "z": 0.95, "haze": 0.0, "sway": 0.0, "frame": Color(1.0, 0.56, 0.24)},
	{"name": "L4_fg_branches", "z": 2.15, "haze": 0.0, "sway": 0.045, "frame": Color(0.42, 0.96, 0.72)},
]

var vp_main: SubViewport
var cam_main: Camera3D
var post_rect: ColorRect
var post_mat: ShaderMaterial
var hud_label: Label

var layer_nodes: Array[MeshInstance3D] = []
var layer_mats: Array[ShaderMaterial] = []
var mist_far: MeshInstance3D
var mist_far_mat: ShaderMaterial
var mist_river: MeshInstance3D
var mist_river_mat: ShaderMaterial
var refl_town: MeshInstance3D
var refl_town_mat: ShaderMaterial
var refl_bridge: MeshInstance3D
var refl_bridge_mat: ShaderMaterial
var lantern_cones: MeshInstance3D
var lantern_cones_mat: ShaderMaterial
var pitfall_mesh: MeshInstance3D
var pitfall_mat: ShaderMaterial
var hero_node: MeshInstance3D
var hero_mat: ShaderMaterial

var t_sec := 0.0
var render_mode := 2
var explode_target := 1.0
var explode_cur := 1.0
var dof_enabled := true
var auto_walk := true
var hero_x := -1.8
var hero_dir := 1.0
var cam_yaw := 0.0
var cam_pitch := -0.04
var dragging := false
var last_mouse := Vector2.ZERO
var is_custom_scene := false
var custom_hero_y := -0.425
var custom_hero_feet_y := -1.075
var custom_brazier_base := Vector3(-3.39, -1.55, 0.95)
var custom_has_bridge_refl := true


func _load_scene_config() -> Dictionary:
	var p := ProjectSettings.globalize_path("res://assets/scene_config.json")
	if not FileAccess.file_exists(p):
		return {}
	var txt := FileAccess.get_file_as_string(p)
	var parsed = JSON.parse_string(txt)
	if parsed is Dictionary:
		return parsed
	return {}


func _load_tex(path: String, mip: bool = false) -> ImageTexture:
	var img := Image.load_from_file(ProjectSettings.globalize_path(path))
	if mip:
		img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


func _plane_size_at_z(z_val: float) -> Vector2:
	var dist := CAM_BASE_Z - z_val
	var h := 2.0 * dist * tan(deg_to_rad(CAM_FOV * 0.5))
	return Vector2(h * (16.0 / 9.0), h)


func _make_quad(world: Node3D, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(1.0, 1.0)
	mi.mesh = qm
	mi.material_override = mat
	world.add_child(mi)
	return mi


func _ready() -> void:
	vp_main = SubViewport.new()
	vp_main.size = Vector2i(NATIVE_W, NATIVE_H)
	vp_main.own_world_3d = true
	vp_main.transparent_bg = false
	vp_main.msaa_3d = Viewport.MSAA_DISABLED
	vp_main.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	vp_main.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(vp_main)

	var world := Node3D.new()
	vp_main.add_child(world)

	var wenv := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.04, 0.06, 0.13, 1.0)
	wenv.environment = env
	world.add_child(wenv)

	cam_main = Camera3D.new()
	cam_main.projection = Camera3D.PROJECTION_PERSPECTIVE
	cam_main.fov = CAM_FOV
	cam_main.near = 0.2
	cam_main.far = 80.0
	cam_main.position = Vector3(0.0, 0.0, CAM_BASE_Z)
	world.add_child(cam_main)
	cam_main.current = true

	var layer_shader := load("res://shaders/hd2d_layer.gdshader") as Shader
	var mist_shader := load("res://shaders/hd2d_mist.gdshader") as Shader
	var refl_shader := load("res://shaders/hd2d_water_refl.gdshader") as Shader
	var cones_shader := load("res://shaders/hd2d_lantern_cones.gdshader") as Shader

	var smooth_nrm_tex := _load_tex("res://assets/raw_normal_smooth.png", true)
	var smooth_dep_tex := _load_tex("res://assets/smooth_depth_640.png", false)
	var noise_tex := _load_tex("res://assets/noise_tile_256.png", true)
	var tex_l1_col := _load_tex("res://assets/L1_harbor_village.png")
	var tex_l1_emi := _load_tex("res://assets/L1_harbor_village_emissive.png")
	var tex_l2_col := _load_tex("res://assets/L2_stone_bridge.png")
	var tex_l2_emi := _load_tex("res://assets/L2_stone_bridge_emissive.png")
	var tex_hero_col := _load_tex("res://assets/hero_walk_sheet.png")

	for i in range(LAYER_SPECS.size()):
		var spec: Dictionary = LAYER_SPECS[i]
		var lname: String = spec["name"]
		var mi := MeshInstance3D.new()
		var qm := QuadMesh.new()
		qm.size = Vector2(1.0, 1.0)
		if i == 4:
			qm.subdivide_width = 24
			qm.subdivide_depth = 14
		mi.mesh = qm

		var mat := ShaderMaterial.new()
		mat.shader = layer_shader
		mat.set_shader_parameter("albedo_tex", _load_tex("res://assets/%s.png" % lname))
		mat.set_shader_parameter("normal_tex_pixel", _load_tex("res://assets/%s_normal.png" % lname))
		mat.set_shader_parameter("normal_tex_smooth", smooth_nrm_tex)
		mat.set_shader_parameter("emissive_tex", _load_tex("res://assets/%s_emissive.png" % lname))
		mat.set_shader_parameter("depth_tex", smooth_dep_tex)
		mat.set_shader_parameter("noise_tex", noise_tex)
		mat.set_shader_parameter("layer_id", float(i))
		mat.set_shader_parameter("u_haze_amount", float(spec["haze"]))
		mat.set_shader_parameter("u_sway_amp", float(spec["sway"]))
		mat.set_shader_parameter("u_frame_color", spec["frame"])
		mi.material_override = mat
		world.add_child(mi)
		layer_nodes.append(mi)
		layer_mats.append(mat)

	# 1) Z-locked Harbor Town Mirror Reflection (z = -2.16)
	refl_town_mat = ShaderMaterial.new(); refl_town_mat.shader = refl_shader
	refl_town_mat.set_shader_parameter("refl_kind", 0)
	refl_town_mat.set_shader_parameter("src_col_tex", tex_l1_col)
	refl_town_mat.set_shader_parameter("src_emi_tex", tex_l1_emi)
	refl_town_mat.set_shader_parameter("hero_col_tex", tex_hero_col)
	refl_town_mat.set_shader_parameter("noise_tex", noise_tex)
	refl_town = _make_quad(world, refl_town_mat)

	# 2) Z-locked Bridge Arches + 3 Lanterns + Live Hero Mirror Reflection (z = -0.06)
	refl_bridge_mat = ShaderMaterial.new(); refl_bridge_mat.shader = refl_shader
	refl_bridge_mat.set_shader_parameter("refl_kind", 1)
	refl_bridge_mat.set_shader_parameter("src_col_tex", tex_l2_col)
	refl_bridge_mat.set_shader_parameter("src_emi_tex", tex_l2_emi)
	refl_bridge_mat.set_shader_parameter("hero_col_tex", tex_hero_col)
	refl_bridge_mat.set_shader_parameter("noise_tex", noise_tex)
	refl_bridge = _make_quad(world, refl_bridge_mat)

	# 3) Real 3D Drifting Alpine Valley Mist (z = -3.7) & Low River Fog (z = -1.1)
	mist_far_mat = ShaderMaterial.new(); mist_far_mat.shader = mist_shader
	mist_far_mat.set_shader_parameter("noise_tex", noise_tex)
	mist_far_mat.set_shader_parameter("u_drift_speed", 0.030)
	mist_far_mat.set_shader_parameter("u_y_top", 0.25)
	mist_far_mat.set_shader_parameter("u_y_bot", 0.56)
	mist_far_mat.set_shader_parameter("u_opacity", 0.44)
	mist_far_mat.set_shader_parameter("u_mist_color", Vector3(0.42, 0.58, 0.86))
	mist_far_mat.set_shader_parameter("u_seed", 0.13)
	mist_far = _make_quad(world, mist_far_mat)

	mist_river_mat = ShaderMaterial.new(); mist_river_mat.shader = mist_shader
	mist_river_mat.set_shader_parameter("noise_tex", noise_tex)
	mist_river_mat.set_shader_parameter("u_drift_speed", -0.020)
	mist_river_mat.set_shader_parameter("u_y_top", 0.47)
	mist_river_mat.set_shader_parameter("u_y_bot", 0.65)
	mist_river_mat.set_shader_parameter("u_opacity", 0.28)
	mist_river_mat.set_shader_parameter("u_mist_color", Vector3(0.36, 0.50, 0.78))
	mist_river_mat.set_shader_parameter("u_warm_boost", 0.46)
	mist_river_mat.set_shader_parameter("u_seed", 0.57)
	mist_river = _make_quad(world, mist_river_mat)

	# 4) Airborne 3D Volumetric Street Lantern Cones + Brazier Fire Glow (z = +0.06)
	lantern_cones_mat = ShaderMaterial.new(); lantern_cones_mat.shader = cones_shader
	lantern_cones = _make_quad(world, lantern_cones_mat)

	# Pitfall #1 Naive Single-Mesh Depth Displacement
	pitfall_mesh = MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = _plane_size_at_z(0.0)
	pm.subdivide_width = 160
	pm.subdivide_depth = 90
	pm.orientation = PlaneMesh.FACE_Z
	pitfall_mesh.mesh = pm
	pitfall_mat = ShaderMaterial.new()
	pitfall_mat.shader = load("res://shaders/pitfall_depth_mesh.gdshader") as Shader
	pitfall_mat.set_shader_parameter("albedo_tex", _load_tex("res://assets/master_640.png"))
	pitfall_mat.set_shader_parameter("raw_depth_tex", _load_tex("res://assets/raw_depth_640.png", true))
	pitfall_mat.set_shader_parameter("disp_strength", 3.8)
	pitfall_mesh.material_override = pitfall_mat
	pitfall_mesh.visible = false
	world.add_child(pitfall_mesh)

	# Playable 4-frame Lantern Traveler
	hero_node = MeshInstance3D.new()
	var hqm := QuadMesh.new()
	hqm.size = Vector2(1.34, 1.34)
	hero_node.mesh = hqm
	hero_mat = ShaderMaterial.new()
	hero_mat.shader = load("res://shaders/hd2d_hero.gdshader") as Shader
	hero_mat.set_shader_parameter("sheet_col", tex_hero_col)
	hero_mat.set_shader_parameter("sheet_nrm", _load_tex("res://assets/hero_normal_sheet.png"))
	hero_mat.set_shader_parameter("sheet_emi", _load_tex("res://assets/hero_emissive_sheet.png"))
	hero_node.material_override = hero_mat
	world.add_child(hero_node)

	var cl := CanvasLayer.new()
	add_child(cl)
	post_rect = ColorRect.new()
	post_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	post_mat = ShaderMaterial.new()
	post_mat.shader = load("res://shaders/hd2d_post.gdshader") as Shader
	post_mat.set_shader_parameter("vp_main", vp_main.get_texture())
	post_mat.set_shader_parameter("vp_alt", vp_main.get_texture())
	post_rect.material = post_mat
	cl.add_child(post_rect)

	var cfg := _load_scene_config()
	is_custom_scene = (str(cfg.get("preset", "")) == "custom")
	if is_custom_scene:
		custom_hero_y = float(cfg.get("hero_y", -0.425))
		custom_hero_feet_y = float(cfg.get("hero_feet_y", -1.075))
		custom_has_bridge_refl = false
		var bw: Array = cfg.get("brazier_world", [-3.39, -1.55, 0.95])
		custom_brazier_base = Vector3(float(bw[0]), float(bw[1]), float(bw[2]))
		var lw: Array = cfg.get("lantern_world", [[-2.697, 0.172, 0.22], [-0.019, 0.172, 0.22], [2.678, 0.172, 0.22]])
		var lu: Array = cfg.get("lantern_uvs", [[0.280, 0.470, 1.0], [0.498, 0.470, 1.0], [0.719, 0.470, 1.0]])
		var bu: Array = cfg.get("brazier_uv", [0.194, 0.758, 0.0])
		var hc: Array = cfg.get("haze_color", [0.08, 0.13, 0.25])
		var sl: Array = cfg.get("sky_light_uv", [0.650, 0.140])
		var gc: Array = cfg.get("godray_color", [0.48, 0.68, 0.96])
		for mat in layer_mats:
			mat.set_shader_parameter("u_is_custom", 1.0)
			mat.set_shader_parameter("u_water_y", float(cfg.get("water_y", 1.25)))
			mat.set_shader_parameter("u_shadow_uv_y", Vector2(float(cfg.get("shadow_uv_min", 0.66)), float(cfg.get("shadow_uv_max", 0.76))))
			mat.set_shader_parameter("u_ambient_boost", float(cfg.get("ambient_boost", 1.0)))
			mat.set_shader_parameter("u_haze_color", Vector3(float(hc[0]), float(hc[1]), float(hc[2])))
			mat.set_shader_parameter("u_lantern_0", Vector3(float(lw[0][0]), float(lw[0][1]), float(lw[0][2])))
			mat.set_shader_parameter("u_lantern_1", Vector3(float(lw[1][0]), float(lw[1][1]), float(lw[1][2])))
			mat.set_shader_parameter("u_lantern_2", Vector3(float(lw[2][0]), float(lw[2][1]), float(lw[2][2])))
			mat.set_shader_parameter("u_lantern_0_str", float(lu[0][2]))
			mat.set_shader_parameter("u_lantern_1_str", float(lu[1][2]))
			mat.set_shader_parameter("u_lantern_2_str", float(lu[2][2]))
			mat.set_shader_parameter("u_brazier_str", float(bu[2]))
		lantern_cones_mat.set_shader_parameter("u_cone_0", Vector3(float(lu[0][0]), float(lu[0][1]), float(lu[0][2])))
		lantern_cones_mat.set_shader_parameter("u_cone_1", Vector3(float(lu[1][0]), float(lu[1][1]), float(lu[1][2])))
		lantern_cones_mat.set_shader_parameter("u_cone_2", Vector3(float(lu[2][0]), float(lu[2][1]), float(lu[2][2])))
		lantern_cones_mat.set_shader_parameter("u_brazier_cone", Vector3(float(bu[0]), float(bu[1]), float(bu[2])))
		post_mat.set_shader_parameter("u_sky_light_uv", Vector2(float(sl[0]), float(sl[1])))
		post_mat.set_shader_parameter("u_godray_color", Vector3(float(gc[0]), float(gc[1]), float(gc[2])))

	hud_label = Label.new()
	hud_label.position = Vector2(22, 18)
	hud_label.add_theme_color_override("font_color", Color(0.92, 0.96, 1.0, 0.92))
	hud_label.add_theme_font_size_override("font_size", 18)
	cl.add_child(hud_label)
	_update_hud()


func _update_hud() -> void:
	var mode_names := {
		2: "[1] FINAL HD-2D (5 NB3 Layers + Pixel 3D Normals + Mirror Water + Lantern Cones + Mist)",
		10: "[2] PITFALL #1: Naive Single-Mesh Raw Depth Displacement (Flying Pixels)",
		1: "[3] PITFALL #2: Raw AI Smooth Normal Map (Greasy Plastic)",
		0: "[4] Flat 2D Concept Image (No Normals / No Parallax)",
		3: "[5] NB3 Camera-Space 3D Surface Normals X-Ray",
		4: "[6] Bilateral-Smoothed Metric Depth X-Ray",
	}
	hud_label.text = "%s\nA/D: Walk  |  Drag Mouse: 3D Orbit  |  E: Layer Explode  |  T: DoF (%s)  |  Space: Auto-Walk  |  H: Hide HUD" % [
		mode_names.get(render_mode, ""),
		"ON" if dof_enabled else "OFF"
	]


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_1: render_mode = 2; _update_hud()
			KEY_2: render_mode = 10; _update_hud()
			KEY_3: render_mode = 1; _update_hud()
			KEY_4: render_mode = 0; _update_hud()
			KEY_5: render_mode = 3; _update_hud()
			KEY_6: render_mode = 4; _update_hud()
			KEY_E: explode_target = 0.0 if explode_target > 0.5 else 1.0
			KEY_T: dof_enabled = not dof_enabled; _update_hud()
			KEY_SPACE: auto_walk = not auto_walk
			KEY_H: hud_label.visible = not hud_label.visible
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		dragging = event.pressed
		last_mouse = event.position
	elif event is InputEventMouseMotion and dragging:
		var delta: Vector2 = event.position - last_mouse
		last_mouse = event.position
		cam_yaw = clampf(cam_yaw - delta.x * 0.0055, -0.44, 0.44)
		cam_pitch = clampf(cam_pitch - delta.y * 0.0040, -0.22, 0.14)


func _process(delta: float) -> void:
	t_sec += delta
	explode_cur = lerpf(explode_cur, explode_target, clampf(delta * 5.0, 0.0, 1.0))

	var move := 0.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
		move = 1.0; auto_walk = false
	elif Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
		move = -1.0; auto_walk = false
	elif auto_walk:
		if hero_x > 4.55:
			hero_dir = -1.0
		elif hero_x < -3.05:
			hero_dir = 1.0
		move = hero_dir

	if abs(move) > 0.01:
		hero_dir = signf(move)
		hero_x = clampf(hero_x + move * 1.45 * delta, -3.45, 4.95)

	var walk_frame := int(floor(t_sec * 7.5)) % 4 if abs(move) > 0.01 else 1
	var bob := sin(t_sec * 15.0) * 0.020 if abs(move) > 0.01 else 0.0
	var hero_z := 0.28 * explode_cur
	var hero_feet := Vector3(hero_x, custom_hero_feet_y, hero_z)
	hero_node.position = Vector3(hero_x, custom_hero_y + bob, hero_z)
	hero_mat.set_shader_parameter("frame_idx", walk_frame)
	hero_mat.set_shader_parameter("facing", hero_dir)
	hero_mat.set_shader_parameter("u_time", t_sec)
	hero_mat.set_shader_parameter("u_mode", 2 if render_mode == 10 else render_mode)

	var hero_light := Vector3(hero_x + 0.36 * hero_dir, custom_hero_y - 0.095 + bob, hero_z + 0.26)
	var is_pitfall_mesh := (render_mode == 10)
	var hero_visible := (not is_pitfall_mesh) and (render_mode != 0 or explode_cur > 0.2)
	pitfall_mesh.visible = is_pitfall_mesh
	hero_node.visible = hero_visible

	for i in range(LAYER_SPECS.size()):
		var z_val := float(LAYER_SPECS[i]["z"]) * explode_cur
		var sz := _plane_size_at_z(z_val)
		var overscan := 1.08 if (i == 0) else 1.0
		layer_nodes[i].visible = not is_pitfall_mesh
		layer_nodes[i].position = Vector3(0.0, 0.0, z_val)
		layer_nodes[i].scale = Vector3(sz.x * overscan, sz.y * overscan, 1.0)
		var mat := layer_mats[i]
		mat.set_shader_parameter("u_mode", 2 if is_pitfall_mesh else render_mode)
		mat.set_shader_parameter("u_time", t_sec)
		mat.set_shader_parameter("u_hero_light_pos", hero_light)
		mat.set_shader_parameter("u_hero_feet_pos", hero_feet)
		mat.set_shader_parameter("u_hero_vis", 1.0 if hero_visible else 0.0)
		mat.set_shader_parameter("u_frame_alpha", 0.0)
		mat.set_shader_parameter("u_brazier_pos", Vector3(custom_brazier_base.x, custom_brazier_base.y, custom_brazier_base.z * explode_cur + 0.12))

	var show_atmo := (not is_pitfall_mesh) and (render_mode == 2) and (explode_cur > 0.35)
	mist_far.visible = show_atmo
	mist_river.visible = show_atmo and (not is_custom_scene)
	refl_town.visible = show_atmo and custom_has_bridge_refl
	refl_bridge.visible = show_atmo and custom_has_bridge_refl
	lantern_cones.visible = show_atmo
	if show_atmo:
		var z_rt := -2.16 * explode_cur
		var sz_rt := _plane_size_at_z(z_rt)
		refl_town.position = Vector3(0.0, 0.0, z_rt); refl_town.scale = Vector3(sz_rt.x, sz_rt.y, 1.0)
		refl_town_mat.set_shader_parameter("u_time", t_sec)

		var z_rb := -0.06 * explode_cur
		var sz_rb := _plane_size_at_z(z_rb)
		refl_bridge.position = Vector3(0.0, 0.0, z_rb); refl_bridge.scale = Vector3(sz_rb.x, sz_rb.y, 1.0)
		refl_bridge_mat.set_shader_parameter("u_time", t_sec)
		refl_bridge_mat.set_shader_parameter("u_hero_u", clampf(hero_x / 12.24 + 0.5, 0.0, 1.0))
		refl_bridge_mat.set_shader_parameter("u_hero_dir", hero_dir)
		refl_bridge_mat.set_shader_parameter("u_hero_frame", walk_frame)
		refl_bridge_mat.set_shader_parameter("u_hero_vis", 1.0 if hero_visible else 0.0)

		var z_mf := -3.7 * explode_cur
		var sz_mf := _plane_size_at_z(z_mf)
		mist_far.position = Vector3(0.0, 0.0, z_mf); mist_far.scale = Vector3(sz_mf.x * 1.06, sz_mf.y * 1.06, 1.0)
		mist_far_mat.set_shader_parameter("u_time", t_sec)

		var z_mr := -1.1 * explode_cur
		var sz_mr := _plane_size_at_z(z_mr)
		mist_river.position = Vector3(0.0, 0.0, z_mr); mist_river.scale = Vector3(sz_mr.x * 1.04, sz_mr.y * 1.04, 1.0)
		mist_river_mat.set_shader_parameter("u_time", t_sec)

		var z_lc := 0.06 * explode_cur
		var sz_lc := _plane_size_at_z(z_lc)
		lantern_cones.position = Vector3(0.0, 0.0, z_lc); lantern_cones.scale = Vector3(sz_lc.x, sz_lc.y, 1.0)
		lantern_cones_mat.set_shader_parameter("u_time", t_sec)

	var yaw := cam_yaw + (sin(t_sec * 0.55) * 0.11 if not dragging else 0.0)
	var pitch := cam_pitch
	var cam_pos := Vector3(
		sin(yaw) * CAM_BASE_Z,
		-sin(pitch) * CAM_BASE_Z * 0.72,
		cos(yaw) * cos(pitch) * CAM_BASE_Z
	)
	cam_main.position = cam_pos
	cam_main.look_at(Vector3(hero_x * 0.14, -0.16, 0.0), Vector3.UP)

	var hero_screen := cam_main.unproject_position(hero_light)
	var hero_uv := Vector2(hero_screen.x / float(NATIVE_W), hero_screen.y / float(NATIVE_H))
	post_mat.set_shader_parameter("u_time", t_sec)
	post_mat.set_shader_parameter("u_dof_strength", 0.58 if (dof_enabled and render_mode == 2) else 0.0)
	post_mat.set_shader_parameter("u_bloom_strength", 0.50 if render_mode == 2 else 0.0)
	post_mat.set_shader_parameter("u_godrays_strength", 1.0 if render_mode == 2 else 0.0)
	post_mat.set_shader_parameter("u_embers_strength", 1.0 if render_mode == 2 else 0.0)
	post_mat.set_shader_parameter("u_hero_uv", hero_uv)
	post_mat.set_shader_parameter("u_hero_aura", 1.0 if (hero_visible and render_mode == 2) else 0.0)
