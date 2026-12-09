shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add;

// V4 Silky Volumetric Airborne Street Lantern Cones & Organic Brazier Fire Glow!
// Zero UV-space Bayer grid -> ZERO 3D rotation Moire interference over the brick walls!
// Uses subtle non-periodic multi-frequency flame warmth so firelight breathes naturally (no wave pulse!).

uniform float u_time = 0.0;
uniform float u_intensity = 1.0;

void fragment() {
    vec2 uv = UV;
    vec3 acc = vec3(0.0);

    // 3 Wrought-Iron Bridge Street Lanterns (x = 0.280, 0.498, 0.719, head y = 0.470)
    float l_xs[3] = float[3](0.280, 0.498, 0.719);
    for (int i = 0; i < 3; i++) {
        float fl = 0.97 + 0.020 * sin(u_time * (4.3 + float(i) * 0.7) + float(i) * 1.9) + 0.010 * sin(u_time * 9.3 + float(i));
        vec2 dv = (uv - vec2(l_xs[i], 0.470)) * vec2(16.0 / 9.0, 1.0);
        float halo = exp(-dot(dv, dv) * 56.0) * 0.48 + exp(-dot(dv, dv) * 260.0) * 0.42;

        float cy = uv.y - 0.468;
        float cone = 0.0;
        if (cy > 0.0 && cy < 0.240) {
            float half_w = 0.012 + cy * 0.30;
            float dx = abs(uv.x - l_xs[i]) / half_w;
            if (dx < 1.0) {
                float edge = pow(1.0 - dx, 1.35);
                float vfade = smoothstep(0.0, 0.028, cy) * smoothstep(0.240, 0.045, cy);
                cone = edge * vfade * 0.56;
            }
        }
        float v = clamp(halo + cone, 0.0, 1.0);
        acc += vec3(1.0, 0.70, 0.26) * v * 0.38 * fl;
    }

    // Left Blazing Iron Brazier warm rising firelight halo (x = 0.194, y = 0.758) — calm organic shimmer!
    vec2 db = (uv - vec2(0.194, 0.758)) * vec2(16.0 / 9.0, 1.0);
    float fb = 0.94 + 0.028 * sin(u_time * 7.9 + 0.4) + 0.018 * sin(u_time * 14.7 + 2.0);
    float br = exp(-dot(db, db) * 48.0) * 0.48 + exp(-dot(db, db) * 210.0) * 0.42;
    acc += vec3(1.0, 0.50, 0.14) * clamp(br, 0.0, 1.0) * 0.36 * fb;

    if (max(acc.r, max(acc.g, acc.b)) < 0.004) {
        discard;
    }
    ALBEDO = acc * u_intensity;
    ALPHA = 1.0;
}
