//!HOOK LUMA
//!BIND HOOKED
//!DESC StreamCut Studio Adaptive Neural Luma Enhance

vec4 hook() {
    vec2 pt = HOOKED_pt;
    float c = HOOKED_tex(HOOKED_pos).x;
    float n = HOOKED_tex(HOOKED_pos + vec2(0.0, -pt.y)).x;
    float s = HOOKED_tex(HOOKED_pos + vec2(0.0,  pt.y)).x;
    float e = HOOKED_tex(HOOKED_pos + vec2( pt.x, 0.0)).x;
    float w = HOOKED_tex(HOOKED_pos + vec2(-pt.x, 0.0)).x;
    float blur = 0.25 * (n + s + e + w);
    float sharp = clamp(c + 0.35 * (c - blur), 0.0, 1.0);
    return vec4(sharp, 0.0, 0.0, 1.0);
}
