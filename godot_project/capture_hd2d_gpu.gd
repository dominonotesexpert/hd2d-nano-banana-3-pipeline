extends SceneTree
## V3 Real-GPU 1920x1080 60 FPS Capture Script for Nano Banana 3 -> HD-2D Showcase Video!
## Uses proven knowledge-base shader architecture:
##  - Strict Opaque Z-buffer (Hero walks ON bridge deck & THROUGH archway with zero clipping!)
##  - Post-lit Hero Boot Contact Shadow + Dynamic Swinging Street-Lantern Cast Shadow
##  - Z-locked Glassy Mirror Water Reflections (puddle_reflection + GDQuest water_2D seamless noise)
##  - 3D Airborne Volumetric Street Lantern Cones + Slanted Crescent Moon God-Rays
##  - 3D Domain-Warped Drifting Alpine Valley & Low River Mist (GDQuest clouds2D pattern)

const OUT_ROOT := "/Volumes/SignalAtlasForX/ContentLab/2026-12-09-hd2d-nano-banana-3-pipeline/frames"
const NATIVE_W := 1920
const NATIVE_H := 1080
const OUT_W := 1920
const OUT_H := 1080
const CAM_FOV := 38.0
const CAM_BASE_Z := 10.0

const LAYER_SPECS := [
	{"name": "L0_sky_mountains", "z": -5.2, "haze": 0.22, "sway": 0.0, "frame": Color(0.32, 0.62, 1.0)},
	{"name": "L1_harbor_village", "z": -2.2, "haze": 0.14, "sway": 0.0, "frame": Color(0.28, 0.85, 1.0)},
	{"name": "L2_stone_bridge", "z": 0.0, "haze": 0.0, "sway": 0.0, "frame": Color(1.0, 0.78, 0.30)},
	{"name": "L3_near_props", "z": 0.95, "haze": 0.0, "sway": 0.0, "frame": Color(1.0, 0.56, 0.24)},
	{"name": "L4_fg_branches", "z": 2.15, "haze": 0.0, "sway": 0.045, "frame": Color(0.42, 0.96, 0.72)},
]

var qa_mode := false
var vp_main: SubViewport
var vp_alt: SubViewport
var vp_post: SubViewport
var cam_main: Camera3D
var cam_alt: Camera3D
var post_mat: ShaderMaterial

var layers_main: Array[MeshInstance3D] = []
var mats_main: Array[ShaderMaterial] = []
var hero_main: MeshInstance3D
var hero_mat_main: ShaderMaterial
var mist_far_main: MeshInstance3D
var mist_far_mat_main: ShaderMaterial
var mist_riv_main: MeshInstance3D
var mist_riv_mat_main: ShaderMaterial
var refl_town_main: MeshInstance3D
var refl_town_mat_main: ShaderMaterial
var refl_bridge_main: MeshInstance3D
var refl_bridge_mat_main: ShaderMaterial
var cones_main: MeshInstance3D
var cones_mat_main: ShaderMaterial

var layers_alt: Array[MeshInstance3D] = []
var mats_alt: Array[ShaderMaterial] = []
var hero_alt: MeshInstance3D
var hero_mat_alt: ShaderMaterial
var pitfall_alt: MeshInstance3D


func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg == "--qa":
			qa_mode = true
	call_deferred("_run")


func _load_tex(path: String, mip: bool = false) -> ImageTexture:
	var img := Image.load_from_file(ProjectSettings.globalize_path(path))
	if mip:
		img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


func _plane_size_at_z(z_val: float) -> Vector2:
	var dist := CAM_BASE_Z - z_val
	var h := 2.0 * dist * tan(deg_to_rad(CAM_FOV * 0.5))
	return Vector2(h * (16.0 / 9.0), h)


func _smoothstep(a: float, b: float, x: float) -> float:
	var t: float = clampf((x - a) / maxf(b - a, 1e-6), 0.0, 1.0)
	return t * t * (3.0 - 2.0 * t)


func _make_quad(world: Node3D, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var qm := QuadMesh.new()
	qm.size = Vector2(1.0, 1.0)
	mi.mesh = qm
	mi.material_override = mat
	world.add_child(mi)
	return mi


func _build_3d_stage(
	sz: Vector2i,
	with_pitfall: bool,
	with_atmo: bool,
	shaders: Dictionary,
	textures: Dictionary
) -> Dictionary:
	var vp := SubViewport.new()
	vp.size = sz
	vp.own_world_3d = true
	vp.transparent_bg = false
	vp.msaa_3d = Viewport.MSAA_DISABLED
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(vp)

	var world := Node3D.new()
	vp.add_child(world)

	var wenv := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.04, 0.06, 0.13, 1.0)
	wenv.environment = env
	world.add_child(wenv)

	var cam := Camera3D.new()
	cam.projection = Camera3D.PROJECTION_PERSPECTIVE
	cam.fov = CAM_FOV
	cam.near = 0.2
	cam.far = 80.0
	cam.position = Vector3(0.0, 0.0, CAM_BASE_Z)
	world.add_child(cam)
	cam.current = true

	var lnodes: Array[MeshInstance3D] = []
	var lmats: Array[ShaderMaterial] = []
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
		mat.shader = shaders["layer"]
		mat.set_shader_parameter("albedo_tex", textures[lname + "_col"])
		mat.set_shader_parameter("normal_tex_pixel", textures[lname + "_nrm"])
		mat.set_shader_parameter("normal_tex_smooth", textures["raw_normal_smooth"])
		mat.set_shader_parameter("emissive_tex", textures[lname + "_emi"])
		mat.set_shader_parameter("depth_tex", textures["smooth_depth"])
		mat.set_shader_parameter("noise_tex", textures["noise"])
		mat.set_shader_parameter("layer_id", float(i))
		mat.set_shader_parameter("u_haze_amount", float(spec["haze"]))
		mat.set_shader_parameter("u_sway_amp", float(spec["sway"]))
		mat.set_shader_parameter("u_frame_color", spec["frame"])
		mi.material_override = mat
		world.add_child(mi)
		lnodes.append(mi)
		lmats.append(mat)

	var out := {"vp": vp, "cam": cam, "lnodes": lnodes, "lmats": lmats}

	if with_atmo:
		var rtm := ShaderMaterial.new(); rtm.shader = shaders["refl"]
		rtm.set_shader_parameter("refl_kind", 0)
		rtm.set_shader_parameter("src_col_tex", textures["L1_harbor_village_col"])
		rtm.set_shader_parameter("src_emi_tex", textures["L1_harbor_village_emi"])
		rtm.set_shader_parameter("hero_col_tex", textures["hero_col"])
		rtm.set_shader_parameter("noise_tex", textures["noise"])
		out["rt"] = _make_quad(world, rtm); out["rt_mat"] = rtm

		var rbm := ShaderMaterial.new(); rbm.shader = shaders["refl"]
		rbm.set_shader_parameter("refl_kind", 1)
		rbm.set_shader_parameter("src_col_tex", textures["L2_stone_bridge_col"])
		rbm.set_shader_parameter("src_emi_tex", textures["L2_stone_bridge_emi"])
		rbm.set_shader_parameter("hero_col_tex", textures["hero_col"])
		rbm.set_shader_parameter("noise_tex", textures["noise"])
		out["rb"] = _make_quad(world, rbm); out["rb_mat"] = rbm

		var mfm := ShaderMaterial.new(); mfm.shader = shaders["mist"]
		mfm.set_shader_parameter("noise_tex", textures["noise"])
		mfm.set_shader_parameter("u_drift_speed", 0.032)
		mfm.set_shader_parameter("u_y_top", 0.25)
		mfm.set_shader_parameter("u_y_bot", 0.56)
		mfm.set_shader_parameter("u_opacity", 0.44)
		mfm.set_shader_parameter("u_mist_color", Vector3(0.42, 0.58, 0.86))
		mfm.set_shader_parameter("u_seed", 0.13)
		out["mf"] = _make_quad(world, mfm); out["mf_mat"] = mfm

		var mrm := ShaderMaterial.new(); mrm.shader = shaders["mist"]
		mrm.set_shader_parameter("noise_tex", textures["noise"])
		mrm.set_shader_parameter("u_drift_speed", -0.022)
		mrm.set_shader_parameter("u_y_top", 0.47)
		mrm.set_shader_parameter("u_y_bot", 0.65)
		mrm.set_shader_parameter("u_opacity", 0.28)
		mrm.set_shader_parameter("u_mist_color", Vector3(0.36, 0.50, 0.78))
		mrm.set_shader_parameter("u_warm_boost", 0.48)
		mrm.set_shader_parameter("u_seed", 0.57)
		out["mr"] = _make_quad(world, mrm); out["mr_mat"] = mrm

		var cm := ShaderMaterial.new(); cm.shader = shaders["cones"]
		out["cones"] = _make_quad(world, cm); out["cones_mat"] = cm

	var hnode := MeshInstance3D.new()
	var hqm := QuadMesh.new()
	hqm.size = Vector2(1.34, 1.34)
	hnode.mesh = hqm
	var hmat := ShaderMaterial.new()
	hmat.shader = shaders["hero"]
	hmat.set_shader_parameter("sheet_col", textures["hero_col"])
	hmat.set_shader_parameter("sheet_nrm", textures["hero_nrm"])
	hmat.set_shader_parameter("sheet_emi", textures["hero_emi"])
	hnode.material_override = hmat
	world.add_child(hnode)
	out["hero"] = hnode; out["hmat"] = hmat

	var pmesh: MeshInstance3D = null
	if with_pitfall:
		pmesh = MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = _plane_size_at_z(0.0)
		pm.subdivide_width = 160
		pm.subdivide_depth = 90
		pm.orientation = PlaneMesh.FACE_Z
		pmesh.mesh = pm
		var pmat := ShaderMaterial.new()
		pmat.shader = shaders["pitfall"]
		pmat.set_shader_parameter("albedo_tex", textures["master_640"])
		pmat.set_shader_parameter("raw_depth_tex", textures["raw_depth"])
		pmat.set_shader_parameter("disp_strength", 3.8)
		pmesh.material_override = pmat
		pmesh.visible = false
		world.add_child(pmesh)
	out["pitfall"] = pmesh
	return out


func _apply_state(cfg: Dictionary) -> void:
	var t: float = cfg["t"]
	var explode: float = cfg["explode"]
	var yaw: float = cfg["yaw"]
	var pitch: float = cfg["pitch"]
	var cam_dist: float = cfg.get("cam_dist", CAM_BASE_Z)
	var look_at_pt: Vector3 = cfg.get("look_at", Vector3(0.0, -0.10, 0.0))
	var hero_x: float = cfg["hero_x"]
	var hero_dir: float = cfg.get("hero_dir", 1.0)
	var hero_vis: bool = cfg.get("hero_vis", true)
	var hero_moving: bool = cfg.get("hero_moving", true)
	var mode_main: int = cfg.get("mode_main", 2)
	var mode_alt: int = cfg.get("mode_alt", 0)
	var alt_pitfall: bool = cfg.get("alt_pitfall", false)
	var frame_alpha: float = cfg.get("frame_alpha", 0.0)
	var split_x: float = cfg.get("split_x", -1.0)
	var split_tilt: float = cfg.get("split_tilt", 0.0)
	var laser_col: Color = cfg.get("laser_col", Color(0.28, 0.90, 1.0))
	var dof_str: float = cfg.get("dof", 0.58)
	var bloom_str: float = cfg.get("bloom", 0.50)
	var godrays_str: float = cfg.get("godrays", 1.0)
	var embers_str: float = cfg.get("embers", 1.0)
	var hero_power: float = cfg.get("hero_power", 1.50)

	var cam_pos := look_at_pt + Vector3(
		sin(yaw) * cam_dist,
		-sin(pitch) * cam_dist * 0.72,
		cos(yaw) * cos(pitch) * cam_dist
	)
	cam_main.position = cam_pos
	cam_main.look_at(look_at_pt, Vector3.UP)
	cam_alt.position = cam_pos
	cam_alt.look_at(look_at_pt, Vector3.UP)

	var walk_frame := int(floor(t * 8.0)) % 4 if hero_moving else 1
	var bob := sin(t * 16.0) * 0.020 if hero_moving else 0.0
	var hero_z := 0.28 * explode
	var hero_pos := Vector3(hero_x, -0.425 + bob, hero_z)
	var hero_feet := Vector3(hero_x, -1.075, hero_z)
	var hero_light := Vector3(hero_x + 0.36 * hero_dir, -0.52 + bob, hero_z + 0.26)
	var brazier_pos := Vector3(-3.39, -1.55, 0.95 * explode + 0.12)

	for stage_idx in range(2):
		var lnodes: Array[MeshInstance3D] = layers_main if stage_idx == 0 else layers_alt
		var lmats: Array[ShaderMaterial] = mats_main if stage_idx == 0 else mats_alt
		var hnode: MeshInstance3D = hero_main if stage_idx == 0 else hero_alt
		var hmat: ShaderMaterial = hero_mat_main if stage_idx == 0 else hero_mat_alt
		var is_pf: bool = (stage_idx == 1 and alt_pitfall)
		var rmode: int = mode_main if stage_idx == 0 else mode_alt

		if stage_idx == 1 and pitfall_alt != null:
			pitfall_alt.visible = is_pf

		hnode.visible = hero_vis and (not is_pf)
		hnode.position = hero_pos
		hmat.set_shader_parameter("frame_idx", walk_frame)
		hmat.set_shader_parameter("facing", hero_dir)
		hmat.set_shader_parameter("u_time", t)
		hmat.set_shader_parameter("u_mode", rmode)

		for i in range(LAYER_SPECS.size()):
			var z_val := float(LAYER_SPECS[i]["z"]) * explode
			var sz := _plane_size_at_z(z_val)
			var overscan := 1.08 if (i == 0 and frame_alpha < 0.01) else 1.0
			lnodes[i].visible = not is_pf
			lnodes[i].position = Vector3(0.0, 0.0, z_val)
			lnodes[i].scale = Vector3(sz.x * overscan, sz.y * overscan, 1.0)
			var mat := lmats[i]
			mat.set_shader_parameter("u_mode", rmode)
			mat.set_shader_parameter("u_time", t)
			mat.set_shader_parameter("u_hero_light_pos", hero_light)
			mat.set_shader_parameter("u_hero_feet_pos", hero_feet)
			mat.set_shader_parameter("u_hero_vis", 1.0 if hero_vis else 0.0)
			mat.set_shader_parameter("u_hero_light_power", hero_power)
			mat.set_shader_parameter("u_brazier_pos", brazier_pos)
			mat.set_shader_parameter("u_frame_alpha", frame_alpha if (stage_idx == 0) else 0.0)

	var show_atmo := (mode_main == 2) and (explode > 0.35)
	mist_far_main.visible = show_atmo
	mist_riv_main.visible = show_atmo
	refl_town_main.visible = show_atmo
	refl_bridge_main.visible = show_atmo
	cones_main.visible = show_atmo
	if show_atmo:
		var z_rt := -2.16 * explode
		var sz_rt := _plane_size_at_z(z_rt)
		refl_town_main.position = Vector3(0.0, 0.0, z_rt); refl_town_main.scale = Vector3(sz_rt.x, sz_rt.y, 1.0)
		refl_town_mat_main.set_shader_parameter("u_time", t)

		var z_rb := -0.06 * explode
		var sz_rb := _plane_size_at_z(z_rb)
		refl_bridge_main.position = Vector3(0.0, 0.0, z_rb); refl_bridge_main.scale = Vector3(sz_rb.x, sz_rb.y, 1.0)
		refl_bridge_mat_main.set_shader_parameter("u_time", t)
		refl_bridge_mat_main.set_shader_parameter("u_hero_u", clampf(hero_x / 12.24 + 0.5, 0.0, 1.0))
		refl_bridge_mat_main.set_shader_parameter("u_hero_dir", hero_dir)
		refl_bridge_mat_main.set_shader_parameter("u_hero_frame", walk_frame)
		refl_bridge_mat_main.set_shader_parameter("u_hero_vis", 1.0 if hero_vis else 0.0)

		var z_mf := -3.7 * explode
		var sz_mf := _plane_size_at_z(z_mf)
		mist_far_main.position = Vector3(0.0, 0.0, z_mf); mist_far_main.scale = Vector3(sz_mf.x * 1.06, sz_mf.y * 1.06, 1.0)
		mist_far_mat_main.set_shader_parameter("u_time", t)

		var z_mr := -1.1 * explode
		var sz_mr := _plane_size_at_z(z_mr)
		mist_riv_main.position = Vector3(0.0, 0.0, z_mr); mist_riv_main.scale = Vector3(sz_mr.x * 1.04, sz_mr.y * 1.04, 1.0)
		mist_riv_mat_main.set_shader_parameter("u_time", t)

		var z_lc := 0.06 * explode
		var sz_lc := _plane_size_at_z(z_lc)
		cones_main.position = Vector3(0.0, 0.0, z_lc); cones_main.scale = Vector3(sz_lc.x, sz_lc.y, 1.0)
		cones_mat_main.set_shader_parameter("u_time", t)

	var h_scr := cam_main.unproject_position(hero_light)
	var h_uv := Vector2(h_scr.x / float(NATIVE_W), h_scr.y / float(NATIVE_H))
	post_mat.set_shader_parameter("u_time", t)
	post_mat.set_shader_parameter("u_dof_strength", dof_str)
	post_mat.set_shader_parameter("u_bloom_strength", bloom_str)
	post_mat.set_shader_parameter("u_godrays_strength", godrays_str)
	post_mat.set_shader_parameter("u_embers_strength", embers_str)
	post_mat.set_shader_parameter("u_split_x", split_x)
	post_mat.set_shader_parameter("u_split_tilt", split_tilt)
	post_mat.set_shader_parameter("u_laser_color", Vector3(laser_col.r, laser_col.g, laser_col.b))
	post_mat.set_shader_parameter("u_hero_uv", h_uv)
	post_mat.set_shader_parameter("u_hero_aura", 1.0 if (hero_vis and mode_main == 2) else 0.0)


func _eval_timeline(fi: int) -> Dictionary:
	var t := float(fi) / 60.0

	if fi < 264:
		var lt := float(fi) / 60.0
		if lt < 0.65:
			return {
				"t": t, "explode": 0.0, "yaw": 0.0, "pitch": 0.0, "cam_dist": 10.0,
				"look_at": Vector3(0.0, 0.0, 0.0), "hero_x": -3.2, "hero_vis": false,
				"mode_main": 0, "frame_alpha": 0.0, "dof": 0.0, "bloom": 0.0, "godrays": 0.0, "embers": 0.0,
			}
		elif lt < 2.65:
			var u := (lt - 0.65) / 2.0
			var exp_p := _smoothstep(0.0, 0.62, u)
			var orb_p := sin(u * PI)
			var yaw := deg_to_rad(24.0) * _smoothstep(0.0, 0.45, u) * (1.0 - 0.35 * _smoothstep(0.68, 1.0, u))
			var pitch := deg_to_rad(-8.5) * _smoothstep(0.0, 0.45, u)
			var frame_a := 0.85 * sin(clampf((u - 0.05) / 0.82, 0.0, 1.0) * PI)
			var lit_on := (u > 0.55)
			return {
				"t": t, "explode": exp_p, "yaw": yaw, "pitch": pitch,
				"cam_dist": 10.0 + 1.45 * orb_p,
				"look_at": Vector3(0.15 * orb_p, -0.15 * exp_p, -0.4 * exp_p),
				"hero_x": -2.4 + 1.4 * maxf(0.0, u - 0.52), "hero_vis": u > 0.54,
				"mode_main": 2 if lit_on else 0, "frame_alpha": frame_a,
				"dof": 0.45 if lit_on else 0.0, "bloom": 0.48 if lit_on else 0.0,
				"godrays": 0.90 if lit_on else 0.0, "embers": 1.0 if lit_on else 0.0, "hero_power": 1.50,
			}
		else:
			var u := (lt - 2.65) / 1.75
			var s := _smoothstep(0.0, 1.0, u)
			var yaw: float = lerpf(deg_to_rad(13.5), deg_to_rad(-5.5), s)
			var pitch: float = lerpf(deg_to_rad(-7.0), deg_to_rad(-3.2), s)
			var hx: float = lerpf(-1.75, 0.95, u)
			return {
				"t": t, "explode": 1.0, "yaw": yaw, "pitch": pitch,
				"cam_dist": lerpf(9.45, 8.65, s),
				"look_at": Vector3(hx * 0.14, -0.16, 0.0),
				"hero_x": hx, "hero_vis": true, "mode_main": 2,
				"frame_alpha": 0.0, "dof": 0.58, "bloom": 0.50, "godrays": 1.0, "embers": 1.0, "hero_power": 1.55,
			}

	elif fi < 480:
		var lt := float(fi - 264) / 60.0
		var u := lt / 3.6
		var hx: float = lerpf(-2.2, 2.2, u)
		var yaw: float = lerpf(deg_to_rad(-8.5), deg_to_rad(8.5), _smoothstep(0.0, 1.0, u))
		if u < 0.50:
			var su := u / 0.50
			var sx: float = lerpf(0.05, 0.96, _smoothstep(0.05, 0.95, su))
			return {
				"t": t, "explode": 1.0, "yaw": yaw, "pitch": deg_to_rad(-4.2), "cam_dist": 9.15,
				"look_at": Vector3(hx * 0.14, -0.14, 0.0), "hero_x": hx, "hero_vis": true,
				"mode_main": 2, "mode_alt": 3, "split_x": sx, "split_tilt": -0.08,
				"laser_col": Color(0.88, 0.48, 1.0), "dof": 0.52, "bloom": 0.48, "godrays": 1.0, "embers": 1.0,
			}
		else:
			var su := (u - 0.50) / 0.50
			var sx: float = lerpf(0.95, 0.04, _smoothstep(0.05, 0.95, su))
			return {
				"t": t, "explode": 1.0, "yaw": yaw, "pitch": deg_to_rad(-4.2), "cam_dist": 9.15,
				"look_at": Vector3(hx * 0.14, -0.14, 0.0), "hero_x": hx, "hero_vis": true,
				"mode_main": 2, "mode_alt": 4, "split_x": sx, "split_tilt": 0.08,
				"laser_col": Color(0.28, 0.92, 1.0), "dof": 0.52, "bloom": 0.48, "godrays": 1.0, "embers": 1.0,
			}

	elif fi < 696:
		var lt := float(fi - 480) / 60.0
		var u := lt / 3.6
		var yaw := sin(u * TAU * 0.85 + 0.35) * deg_to_rad(23.0)
		var pitch := deg_to_rad(-6.5) + cos(u * TAU * 0.85) * deg_to_rad(2.5)
		var sx := 0.50 + sin(u * PI * 1.4) * 0.12
		return {
			"t": t, "explode": 1.0, "yaw": yaw, "pitch": pitch, "cam_dist": 9.8,
			"look_at": Vector3(0.0, -0.08, 0.0), "hero_x": lerpf(-1.2, 2.2, u), "hero_vis": true,
			"mode_main": 2, "alt_pitfall": true, "split_x": sx, "split_tilt": 0.0,
			"laser_col": Color(1.0, 0.38, 0.32), "dof": 0.46, "bloom": 0.48, "godrays": 0.95, "embers": 1.0,
		}

	elif fi < 912:
		var lt := float(fi - 696) / 60.0
		var u := lt / 3.6
		var hx: float = lerpf(-1.55, 1.85, u)
		var sx := 0.50 + sin(u * PI * 1.5 - 0.4) * 0.18
		return {
			"t": t, "explode": 1.0, "yaw": lerpf(deg_to_rad(-7.0), deg_to_rad(7.0), u),
			"pitch": deg_to_rad(-3.2), "cam_dist": 6.45,
			"look_at": Vector3(hx * 0.50, -0.58, 0.0), "hero_x": hx, "hero_vis": true,
			"mode_main": 2, "mode_alt": 1, "split_x": sx, "split_tilt": 0.0,
			"laser_col": Color(1.0, 0.80, 0.28), "dof": 0.40, "bloom": 0.50, "godrays": 0.85, "embers": 1.0, "hero_power": 1.65,
		}

	elif fi < 1104:
		var lt := float(fi - 912) / 60.0
		var u := lt / 3.2
		var hx: float = lerpf(1.75, 4.95, u)
		var yaw: float = lerpf(deg_to_rad(-8.0), deg_to_rad(-2.0), _smoothstep(0.0, 1.0, u))
		return {
			"t": t, "explode": 1.0, "yaw": yaw, "pitch": deg_to_rad(-3.4), "cam_dist": 6.15,
			"look_at": Vector3(lerpf(1.05, 1.65, _smoothstep(0.0, 1.0, u)), -0.32, 0.1),
			"hero_x": hx, "hero_vis": true, "mode_main": 2,
			"dof": 0.54, "bloom": 0.52, "godrays": 1.0, "embers": 1.0, "hero_power": 1.65,
		}

	else:
		var lt := float(fi - 1104) / 60.0
		var u := lt / 3.6
		var hx: float = lerpf(-2.6, 2.4, u)
		var yaw: float = lerpf(deg_to_rad(-7.2), deg_to_rad(7.2), _smoothstep(0.0, 1.0, u))
		var pitch: float = lerpf(deg_to_rad(-4.5), deg_to_rad(-2.6), _smoothstep(0.0, 1.0, u))
		return {
			"t": t, "explode": 1.0, "yaw": yaw, "pitch": pitch,
			"cam_dist": lerpf(8.75, 8.25, _smoothstep(0.0, 1.0, u)),
			"look_at": Vector3(hx * 0.10, -0.14, 0.0),
			"hero_x": hx, "hero_vis": true, "mode_main": 2,
			"dof": 0.62, "bloom": 0.52, "godrays": 1.05, "embers": 1.0, "hero_power": 1.58,
		}


func _run() -> void:
	var shaders := {
		"layer": load("res://shaders/hd2d_layer.gdshader") as Shader,
		"hero": load("res://shaders/hd2d_hero.gdshader") as Shader,
		"pitfall": load("res://shaders/pitfall_depth_mesh.gdshader") as Shader,
		"mist": load("res://shaders/hd2d_mist.gdshader") as Shader,
		"refl": load("res://shaders/hd2d_water_refl.gdshader") as Shader,
		"cones": load("res://shaders/hd2d_lantern_cones.gdshader") as Shader,
		"post": load("res://shaders/hd2d_post.gdshader") as Shader,
	}

	var textures := {
		"raw_normal_smooth": _load_tex("res://assets/raw_normal_smooth.png", true),
		"smooth_depth": _load_tex("res://assets/smooth_depth_640.png", false),
		"raw_depth": _load_tex("res://assets/raw_depth_640.png", true),
		"master_640": _load_tex("res://assets/master_640.png", false),
		"noise": _load_tex("res://assets/noise_tile_256.png", true),
		"hero_col": _load_tex("res://assets/hero_walk_sheet.png", false),
		"hero_nrm": _load_tex("res://assets/hero_normal_sheet.png", false),
		"hero_emi": _load_tex("res://assets/hero_emissive_sheet.png", false),
	}
	for spec in LAYER_SPECS:
		var lname: String = spec["name"]
		textures[lname + "_col"] = _load_tex("res://assets/%s.png" % lname, false)
		textures[lname + "_nrm"] = _load_tex("res://assets/%s_normal.png" % lname, false)
		textures[lname + "_emi"] = _load_tex("res://assets/%s_emissive.png" % lname, false)

	var st_main := _build_3d_stage(Vector2i(NATIVE_W, NATIVE_H), false, true, shaders, textures)
	var st_alt := _build_3d_stage(Vector2i(NATIVE_W, NATIVE_H), true, false, shaders, textures)

	vp_main = st_main["vp"]; cam_main = st_main["cam"]
	layers_main = st_main["lnodes"]; mats_main = st_main["lmats"]
	hero_main = st_main["hero"]; hero_mat_main = st_main["hmat"]
	mist_far_main = st_main["mf"]; mist_far_mat_main = st_main["mf_mat"]
	mist_riv_main = st_main["mr"]; mist_riv_mat_main = st_main["mr_mat"]
	refl_town_main = st_main["rt"]; refl_town_mat_main = st_main["rt_mat"]
	refl_bridge_main = st_main["rb"]; refl_bridge_mat_main = st_main["rb_mat"]
	cones_main = st_main["cones"]; cones_mat_main = st_main["cones_mat"]

	vp_alt = st_alt["vp"]; cam_alt = st_alt["cam"]
	layers_alt = st_alt["lnodes"]; mats_alt = st_alt["lmats"]
	hero_alt = st_alt["hero"]; hero_mat_alt = st_alt["hmat"]
	pitfall_alt = st_alt["pitfall"]

	vp_post = SubViewport.new()
	vp_post.size = Vector2i(OUT_W, OUT_H)
	vp_post.transparent_bg = false
	vp_post.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(vp_post)

	var cr := ColorRect.new()
	cr.size = Vector2(OUT_W, OUT_H)
	post_mat = ShaderMaterial.new()
	post_mat.shader = shaders["post"]
	post_mat.set_shader_parameter("vp_main", vp_main.get_texture())
	post_mat.set_shader_parameter("vp_alt", vp_alt.get_texture())
	cr.material = post_mat
	vp_post.add_child(cr)

	await process_frame
	await process_frame

	if qa_mode:
		var qa_dir := OUT_ROOT + "/qa"
		DirAccess.make_dir_recursive_absolute(qa_dir)
		var qa_frames := [
			[96, "v4_qa_01_explode.png"],
			[560, "v4_qa_03_pitfall1.png"],
			[780, "v4_qa_04_pitfall2.png"],
			[960, "v4_qa_05_act5_lantern3.png"],
			[1058, "v4_qa_07_act5_arch_inside.png"],
			[1140, "v4_qa_braz_0.png"],
			[1146, "v4_qa_braz_1.png"],
			[1152, "v4_qa_braz_2.png"],
			[1158, "v4_qa_braz_3.png"],
			[1238, "v4_qa_08_finale_wide.png"],
		]
		for item in qa_frames:
			var fi: int = item[0]
			var fname: String = item[1]
			_apply_state(_eval_timeline(fi))
			await process_frame
			await process_frame
			var img := vp_post.get_texture().get_image()
			img.save_png(qa_dir + "/" + fname)
			print("QA v4 Saved: ", fname)
		print("ALL V4 QA FRAMES CAPTURED!")
		quit(0)
		return

	var seq_dir := OUT_ROOT + "/gpu_seq"
	DirAccess.make_dir_recursive_absolute(seq_dir)
	var raw_path := seq_dir + "/v4_1080p60.rgb24"
	var raw_f := FileAccess.open(raw_path, FileAccess.WRITE)
	assert(raw_f != null, "Failed to open raw RGB24 stream!")
	var total := 1320
	for fi in range(total):
		_apply_state(_eval_timeline(fi))
		await process_frame
		await process_frame
		var img := vp_post.get_texture().get_image()
		if img.get_format() != Image.FORMAT_RGB8:
			img.convert(Image.FORMAT_RGB8)
		raw_f.store_buffer(img.get_data())
		if fi == 96 or fi == 1238:
			img.save_png("%s/f_%04d.png" % [seq_dir, fi])
		if fi % 120 == 0 or fi == total - 1:
			print("Captured GPU v4 frame %d / %d" % [fi + 1, total])
	raw_f.close()

	print("ALL 1320 V4 REAL-GPU 1080p60 FRAMES CAPTURED!")
	quit(0)
