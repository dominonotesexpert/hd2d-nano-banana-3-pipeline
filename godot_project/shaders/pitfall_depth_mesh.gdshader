shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_opaque;

// Pitfall #1 REAL PROOF: Naive Single-Mesh Depth Displacement straight from raw AI depth map!
// Strictly opaque (no ALPHA assignment).

uniform sampler2D albedo_tex : filter_nearest, repeat_disable;
uniform sampler2D raw_depth_tex : filter_linear, repeat_disable;
uniform float disp_strength = 3.8;

void vertex() {
    float d = texture(raw_depth_tex, UV).r;
    vec3 p = VERTEX;
    p.z += (d - 0.62) * disp_strength;
    VERTEX = p;
}

void fragment() {
    ALBEDO = texture(albedo_tex, UV).rgb;
}
