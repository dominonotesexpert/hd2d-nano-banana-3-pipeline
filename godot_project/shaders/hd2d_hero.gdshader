shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_opaque;

// V4 Octopath-Grade Anti-Crawl Playable 4-Frame HD-2D Lantern Traveler Shader!
// STRICTLY OPAQUE CUTOUT (NO ALPHA write -> 100% hardware Z-buffer!).
// Frame-clamped Sharp-Bilinear on 64x64 sprite cells keeps every pixel razor-sharp while eliminating
// sub-pixel silhouette crawl during 3D zoom & orbit!

uniform sampler2D sheet_col : filter_nearest, repeat_disable;
uniform sampler2D sheet_nrm : filter_nearest, repeat_disable;
uniform sampler2D sheet_emi : filter_nearest, repeat_disable;

uniform int frame_idx = 0;
uniform float facing = 1.0;
uniform int u_mode = 2; // 0=Flat, 1=Plastic, 2=HD-2D, 3=Normal, 4=Depth
uniform float u_time = 0.0;
uniform vec3 u_lantern_0 = vec3(-2.697, 0.172, 0.22);
uniform vec3 u_lantern_1 = vec3(-0.019, 0.172, 0.22);
uniform vec3 u_lantern_2 = vec3( 2.678, 0.172, 0.22);

varying vec3 v_world_pos;

const float CELL_S = 64.0;
const vec2 INV_SHEET = vec2(1.0 / 256.0, 1.0 / 64.0);

vec4 sample_sharp_cell_rgba(sampler2D tex, vec2 cuv, int f_idx) {
    vec2 tc = cuv * CELL_S - 0.5;
    vec2 i = floor(tc);
    vec2 f = tc - i;
    vec2 fw = max(fwidth(tc), vec2(0.001));
    vec2 w = clamp((f - 0.5) / fw + 0.5, 0.0, 1.0);

    float fx0 = clamp(i.x, 0.0, CELL_S - 1.0);
    float fx1 = clamp(i.x + 1.0, 0.0, CELL_S - 1.0);
    float fy0 = clamp(i.y, 0.0, CELL_S - 1.0);
    float fy1 = clamp(i.y + 1.0, 0.0, CELL_S - 1.0);
    float x_off = float(f_idx) * CELL_S;

    vec4 c00 = texture(tex, vec2(x_off + fx0 + 0.5, fy0 + 0.5) * INV_SHEET);
    vec4 c10 = texture(tex, vec2(x_off + fx1 + 0.5, fy0 + 0.5) * INV_SHEET);
    vec4 c01 = texture(tex, vec2(x_off + fx0 + 0.5, fy1 + 0.5) * INV_SHEET);
    vec4 c11 = texture(tex, vec2(x_off + fx1 + 0.5, fy1 + 0.5) * INV_SHEET);

    float w00 = (1.0 - w.x) * (1.0 - w.y);
    float w10 = w.x * (1.0 - w.y);
    float w01 = (1.0 - w.x) * w.y;
    float w11 = w.x * w.y;

    float a_out = c00.a * w00 + c10.a * w10 + c01.a * w01 + c11.a * w11;
    vec3 rgb_sum = c00.rgb * (c00.a * w00) + c10.rgb * (c10.a * w10)
                 + c01.rgb * (c01.a * w01) + c11.rgb * (c11.a * w11);
    vec3 rgb_out = (a_out > 0.001) ? (rgb_sum / a_out) : c00.rgb;
    return vec4(rgb_out, a_out);
}

void vertex() {
    v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
    vec2 cell_uv = UV;
    if (facing < 0.0) {
        cell_uv.x = 1.0 - cell_uv.x;
    }

    vec4 alb = sample_sharp_cell_rgba(sheet_col, cell_uv, frame_idx);
    if (alb.a < 0.5) {
        discard;
    }

    vec3 n_raw = sample_sharp_cell_rgba(sheet_nrm, cell_uv, frame_idx).rgb * 2.0 - 1.0;
    if (facing < 0.0) n_raw.x = -n_raw.x;
    vec3 N = normalize(vec3(n_raw.x, n_raw.y, max(n_raw.z, 0.25)));
    vec4 emi = sample_sharp_cell_rgba(sheet_emi, cell_uv, frame_idx);

    if (u_mode == 3) {
        ALBEDO = N * 0.5 + 0.5;
    } else if (u_mode == 4) {
        ALBEDO = vec3(0.78, 0.86, 0.94);
    } else if (u_mode == 0) {
        ALBEDO = alb.rgb;
    } else {
        float flick = 0.96 + 0.025 * sin(u_time * 7.1) + 0.015 * sin(u_time * 13.7 + 1.1);

        vec3 moon_dir = normalize(vec3(0.46, 0.76, 0.46));
        float m_band = 0.10 + 0.24 * smoothstep(0.48, 0.56, max(dot(N, moon_dir), 0.0));

        vec3 hand_dir = normalize(vec3(0.85 * facing, -0.18, 0.48));
        float h_ndl = max(dot(N, hand_dir), 0.0);
        float h_band = 0.06 + 0.26 * smoothstep(0.19, 0.25, h_ndl) + 0.26 * smoothstep(0.55, 0.61, h_ndl);

        float lan_boost = 0.0;
        vec3 ls[3] = vec3[3](u_lantern_0, u_lantern_1, u_lantern_2);
        for (int i = 0; i < 3; i++) {
            vec3 d = ls[i] - v_world_pos;
            float att = clamp(1.0 - length(d.xy) / 2.1, 0.0, 1.0);
            float ndl_l = max(dot(N, normalize(vec3(d.x, d.y, 0.5))), 0.0);
            lan_boost += att * att * (0.14 + 0.32 * smoothstep(0.31, 0.39, ndl_l));
        }

        vec3 light = vec3(0.40, 0.45, 0.62)
            + vec3(0.28, 0.42, 0.68) * m_band
            + vec3(0.92, 0.64, 0.28) * h_band * flick
            + vec3(0.95, 0.68, 0.30) * lan_boost;

        vec3 col = alb.rgb * light;
        col = col / (1.0 + max(col - vec3(0.82), vec3(0.0)) * 0.85);

        if (emi.a > 0.5) {
            col = vec3(1.0, 0.90, 0.52) * (1.08 * flick);
        }
        ALBEDO = clamp(col, 0.0, 1.0);
    }
}
