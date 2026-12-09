shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_mix;

// V4 Z-Locked Glassy Mirror Water Reflections (puddle_reflection + GDQuest water_2D)!
// Smooth dual-scrolling seamless FBM ripples with zero UV-space Bayer Moire!
// Two Z-locked instances stay 100% anchored under buildings & bridge during any 3D orbit:
//   - refl_kind = 0 (z = -2.16): L1 Harbor Village + Glowing Amber Windows + Cliff mirror
//   - refl_kind = 1 (z = -0.06): L2 Stone Bridge Arches + 3 Street Lanterns + Brazier + Live Hero mirror!

uniform sampler2D src_col_tex : filter_nearest, repeat_disable;
uniform sampler2D src_emi_tex : filter_nearest, repeat_disable;
uniform sampler2D hero_col_tex : filter_nearest, repeat_disable;
uniform sampler2D noise_tex : filter_linear, repeat_enable;

uniform int refl_kind = 0;
uniform float u_time = 0.0;
uniform float u_hero_u = 0.5;
uniform float u_hero_dir = 1.0;
uniform int u_hero_frame = 0;
uniform float u_hero_vis = 1.0;

void fragment() {
    vec2 uv = UV;
    vec2 px = uv * vec2(640.0, 360.0);

    // Smooth continuous dual-scrolling seamless FBM ripple field (GDQuest water_2D pattern — ZERO zebra bars!)
    float t_w = u_time * 0.90;
    vec2 n_uv1 = vec2(uv.x * 2.4 + t_w * 0.045, uv.y * 6.5 - t_w * 0.090);
    vec2 n_uv2 = vec2(uv.x * 4.2 - t_w * 0.032, uv.y * 10.5 + t_w * 0.065);
    vec3 ns1 = texture(noise_tex, n_uv1).rgb;
    vec3 ns2 = texture(noise_tex, n_uv2).rgb;
    float wave_h = ns1.r * 0.58 + ns2.g * 0.42;
    float wave_dx = (ns1.g - 0.5) * 1.3 + (ns2.r - 0.5) * 0.9;

    float facet = smoothstep(0.30, 0.74, wave_h);
    float shimmer = mix(0.64, 1.12, facet);

    if (refl_kind == 0) {
        float shore_y = 197.0;
        float side_fade = 1.0;
        if (px.x < 308.0) {
            // Exact piecewise polyline matching L1 stone quay waterline (zero diagonal gap!)
            if (px.x < 125.0) {
                shore_y = mix(277.0, 231.0, px.x / 125.0);
            } else if (px.x < 182.0) {
                shore_y = mix(231.0, 214.0, (px.x - 125.0) / 57.0);
            } else if (px.x < 242.0) {
                shore_y = mix(214.0, 204.0, (px.x - 182.0) / 60.0);
            } else {
                shore_y = mix(204.0, 196.0, (px.x - 242.0) / 66.0);
            }
            side_fade = smoothstep(308.0, 297.0, px.x);
        } else if (px.x >= 372.0) {
            shore_y = mix(193.0, 206.0, clamp((px.x - 372.0) / 268.0, 0.0, 1.0));
            side_fade = smoothstep(372.0, 386.0, px.x);
        } else {
            discard;
        }

        float below = px.y - shore_y;
        if (below <= 0.0 || below > 136.0) {
            discard;
        }

        float row_amp = clamp(below / 20.0, 0.30, 1.0) * 3.0;
        float dx_px = wave_dx * row_amp;
        float dy_px = (ns2.b - 0.5) * 2.0;
        float src_y = shore_y - below * 0.88 + dy_px;
        vec2 ruv = clamp(vec2((px.x + dx_px) / 640.0, src_y / 360.0), vec2(0.002), vec2(0.998));

        vec4 ref_c = texture(src_col_tex, ruv);
        if (ref_c.a < 0.5) {
            discard;
        }
        float ref_e = texture(src_emi_tex, ruv).r;
        float fade = smoothstep(132.0, 6.0, below) * smoothstep(0.0, 3.5, below) * side_fade;

        vec3 base_ref = ref_c.rgb * vec3(0.42, 0.54, 0.78) * shimmer;
        vec3 warm_win = vec3(1.0, 0.78, 0.32) * (1.28 * shimmer);
        vec3 col = mix(base_ref, warm_win, clamp(ref_e * 1.45, 0.0, 1.0));

        if (below < 3.0) {
            float foam = smoothstep(0.48, 0.68, wave_h);
            col = mix(col, vec3(0.56, 0.72, 0.92), foam * 0.42 * side_fade);
        }

        ALBEDO = clamp(col, 0.0, 1.0);
        ALPHA = clamp(fade * (0.48 + 0.40 * ref_e), 0.0, 0.86);
    } else {
        if (px.y < 268.0) {
            discard;
        }
        float below_br = px.y - 268.0;
        float row_amp = clamp(below_br / 26.0, 0.35, 1.0) * 3.5;
        float dx_px = wave_dx * row_amp;
        float dy_px = (ns2.b - 0.5) * 2.2;

        vec3 out_col = vec3(0.0);
        float out_a = 0.0;

        float src_y_arch = 316.0 - max(0.0, px.y - 262.0) * 0.90 + dy_px;
        vec2 ruv_br = clamp(vec2((px.x + dx_px) / 640.0, src_y_arch / 360.0), vec2(0.002), vec2(0.998));
        vec4 br_c = texture(src_col_tex, ruv_br);
        if (br_c.a > 0.5) {
            out_col = br_c.rgb * vec3(0.28, 0.36, 0.56) * shimmer;
            out_a = 0.68 * smoothstep(360.0, 276.0, px.y);
        }

        if (u_hero_vis > 0.5) {
            float hero_px_x = u_hero_u * 640.0;
            float hx_rel = (px.x + dx_px * 1.25 - hero_px_x) / 62.0 + 0.5;
            float hy_rel = 1.0 - (px.y - 294.0) / 56.0;
            if (hx_rel > 0.0 && hx_rel < 1.0 && hy_rel > 0.0 && hy_rel < 1.0) {
                float sx = (u_hero_dir < 0.0) ? (1.0 - hx_rel) : hx_rel;
                vec2 huv = vec2((float(u_hero_frame) + sx) * 0.25, hy_rel);
                vec4 hc = texture(hero_col_tex, huv);
                if (hc.a > 0.5) {
                    vec3 href = hc.rgb * vec3(0.38, 0.48, 0.70) * shimmer;
                    out_col = mix(out_col, href, 0.62);
                    out_a = max(out_a, 0.56 * smoothstep(355.0, 298.0, px.y));
                }
            }
            float lan_u = u_hero_u + 0.030 * u_hero_dir;
            float d_hl = abs(uv.x - lan_u + wave_dx * 0.016);
            float hl_col = exp(-d_hl * d_hl * 460.0) * smoothstep(0.74, 0.84, uv.y) * smoothstep(1.0, 0.80, uv.y);
            float hl_spark = smoothstep(0.34, 0.72, wave_h);
            float hl_str = hl_col * (0.28 + 0.72 * hl_spark);
            if (hl_str > 0.03) {
                float fl = 0.96 + 0.04 * sin(u_time * 7.4);
                out_col = mix(out_col, vec3(1.0, 0.78, 0.34) * 1.18 * fl, clamp(hl_str * 1.35, 0.0, 0.92));
                out_a = max(out_a, clamp(hl_str * 0.95, 0.0, 0.88));
            }
        }

        float l_us[3] = float[3](0.280, 0.498, 0.719);
        for (int i = 0; i < 3; i++) {
            float d_l = abs(uv.x - l_us[i] + wave_dx * 0.014);
            float l_col = exp(-d_l * d_l * 720.0) * smoothstep(0.74, 0.86, uv.y) * smoothstep(1.0, 0.82, uv.y);
            float l_spark = smoothstep(0.36, 0.72, wave_h);
            float l_str = l_col * (0.24 + 0.76 * l_spark);
            if (l_str > 0.03) {
                float fl = 0.97 + 0.03 * sin(u_time * 4.8 + float(i) * 2.1);
                out_col = mix(out_col, vec3(1.0, 0.72, 0.26) * 1.14 * fl, clamp(l_str * 1.25, 0.0, 0.90));
                out_a = max(out_a, clamp(l_str * 0.85, 0.0, 0.82));
            }
        }

        float d_b = abs(uv.x - 0.215 + wave_dx * 0.016);
        float b_str = exp(-d_b * d_b * 340.0) * smoothstep(0.78, 0.94, uv.y) * (0.35 + 0.65 * smoothstep(0.38, 0.70, wave_h));
        if (b_str > 0.03) {
            float fb = 0.94 + 0.04 * sin(u_time * 8.1) + 0.02 * sin(u_time * 15.3);
            out_col = mix(out_col, vec3(1.0, 0.50, 0.16) * fb, clamp(b_str * 1.2, 0.0, 0.88));
            out_a = max(out_a, clamp(b_str * 0.82, 0.0, 0.80));
        }

        if (out_a < 0.02) {
            discard;
        }
        ALBEDO = clamp(out_col, 0.0, 1.0);
        ALPHA = out_a;
    }
}
