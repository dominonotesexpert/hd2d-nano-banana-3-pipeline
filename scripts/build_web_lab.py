#!/usr/bin/env python3
"""Build V3 Self-Contained Offline-Ready WebGL2 HD-2D Interactive Lab (demo/index.html).

100% feature parity with Godot 4.7 V3:
  - Strict Z-buffered 5 NB3 layers + Playable Lantern Traveler walking ON bridge & THROUGH archway
  - Post-lighting Grounded Hero Contact Shadow + Swinging Street-Lantern Cast Shadow
  - Z-locked Glassy Mirror Canal Water Reflections (puddle_reflection + GDQuest water_2D seamless noise)
  - 3D Airborne Volumetric Street Lantern Cones + Slanted Crescent Moon God-Rays
  - 3D Domain-Warped Drifting Alpine Valley & Low River Mist (GDQuest clouds2D pattern)
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path("/Volumes/SignalAtlasForX/ContentLab/2026-12-09-hd2d-nano-banana-3-pipeline")
BAKED = ROOT / "assets" / "baked"
OUT_HTML = ROOT / "demo" / "index.html"

ASSET_KEYS = [
    ("L0_col", "L0_sky_mountains.png"),
    ("L0_nrm", "L0_sky_mountains_normal.png"),
    ("L0_emi", "L0_sky_mountains_emissive.png"),
    ("L1_col", "L1_harbor_village.png"),
    ("L1_nrm", "L1_harbor_village_normal.png"),
    ("L1_emi", "L1_harbor_village_emissive.png"),
    ("L2_col", "L2_stone_bridge.png"),
    ("L2_nrm", "L2_stone_bridge_normal.png"),
    ("L2_emi", "L2_stone_bridge_emissive.png"),
    ("L3_col", "L3_near_props.png"),
    ("L3_nrm", "L3_near_props_normal.png"),
    ("L3_emi", "L3_near_props_emissive.png"),
    ("L4_col", "L4_fg_branches.png"),
    ("L4_nrm", "L4_fg_branches_normal.png"),
    ("L4_emi", "L4_fg_branches_emissive.png"),
    ("raw_nrm", "raw_normal_smooth.png"),
    ("raw_dep", "raw_depth_640.png"),
    ("smooth_dep", "smooth_depth_640.png"),
    ("master_640", "master_640.png"),
    ("noise_256", "noise_tile_256.png"),
    ("hero_col", "hero_walk_sheet.png"),
    ("hero_nrm", "hero_normal_sheet.png"),
    ("hero_emi", "hero_emissive_sheet.png"),
]


def load_b64_map() -> dict:
    out = {}
    for k, fn in ASSET_KEYS:
        raw = (BAKED / fn).read_bytes()
        out[k] = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
    return out


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Nano Banana 3 → Playable HD-2D Pixel Scene Lab (WebGL2 V4)</title>
<style>
  :root {
    --bg: #080c18;
    --panel: rgba(11, 16, 31, 0.88);
    --border: rgba(84, 212, 255, 0.28);
    --accent: #4ae2ff;
    --gold: #ffbe55;
    --danger: #ff5d55;
    --text: #e9f2ff;
    --muted: #8ea2c8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: radial-gradient(circle at 50% 20%, #121c38 0%, #070a14 75%);
    color: var(--text);
    font-family: ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 16px;
    user-select: none;
  }
  header {
    width: 100%;
    max-width: 1280px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    gap: 12px;
    flex-wrap: wrap;
  }
  .title-block h1 {
    font-size: 19px;
    font-weight: 700;
    letter-spacing: 0.2px;
    display: flex;
    align-items: center;
    gap: 9px;
  }
  .badge {
    font-size: 11px;
    font-weight: 700;
    padding: 3px 8px;
    border-radius: 999px;
    background: rgba(255, 190, 85, 0.16);
    border: 1px solid rgba(255, 190, 85, 0.55);
    color: var(--gold);
    text-transform: uppercase;
    letter-spacing: 0.6px;
  }
  .subtitle { font-size: 12.5px; color: var(--muted); margin-top: 3px; }
  .stage-wrap {
    position: relative;
    width: 100%;
    max-width: 1280px;
    aspect-ratio: 16 / 9;
    border-radius: 14px;
    overflow: hidden;
    border: 1px solid var(--border);
    box-shadow: 0 24px 64px rgba(0,0,0,0.65), 0 0 32px rgba(74, 226, 255, 0.08);
    background: #060912;
    cursor: grab;
  }
  .stage-wrap:active { cursor: grabbing; }
  canvas {
    width: 100%;
    height: 100%;
    display: block;
    image-rendering: pixelated;
  }
  .split-labels {
    position: absolute;
    top: 14px;
    left: 14px;
    right: 14px;
    display: flex;
    justify-content: space-between;
    pointer-events: none;
  }
  .pill {
    padding: 6px 12px;
    border-radius: 9px;
    background: rgba(9, 13, 25, 0.84);
    border: 1px solid rgba(90, 220, 255, 0.45);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.3px;
    backdrop-filter: blur(6px);
  }
  .pill.left { border-color: rgba(255, 118, 92, 0.65); color: #ffd4cb; }
  .pill.right { border-color: rgba(255, 198, 92, 0.72); color: #ffe8b5; }
  .hint-bar {
    position: absolute;
    bottom: 12px;
    left: 50%;
    transform: translateX(-50%);
    padding: 5px 13px;
    border-radius: 999px;
    background: rgba(8, 12, 24, 0.78);
    border: 1px solid rgba(140, 175, 230, 0.28);
    font-size: 11.5px;
    color: var(--muted);
    pointer-events: none;
    white-space: nowrap;
  }
  .controls {
    width: 100%;
    max-width: 1280px;
    margin-top: 12px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 14px 16px;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 14px;
    backdrop-filter: blur(10px);
  }
  .ctrl-group { display: flex; flex-direction: column; gap: 8px; }
  .ctrl-label {
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    color: var(--muted);
    display: flex;
    justify-content: space-between;
  }
  .btn-row { display: flex; flex-wrap: wrap; gap: 6px; }
  button {
    background: rgba(24, 34, 62, 0.78);
    color: var(--text);
    border: 1px solid rgba(120, 160, 225, 0.30);
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.14s ease;
  }
  button:hover { border-color: var(--accent); background: rgba(40, 62, 108, 0.85); }
  button.active {
    background: rgba(74, 226, 255, 0.20);
    border-color: var(--accent);
    color: #fff;
    box-shadow: 0 0 12px rgba(74, 226, 255, 0.25);
  }
  button.warn.active {
    background: rgba(255, 93, 85, 0.22);
    border-color: var(--danger);
    box-shadow: 0 0 12px rgba(255, 93, 85, 0.28);
  }
  input[type="range"] { width: 100%; accent-color: var(--gold); cursor: pointer; }
  .val { color: var(--gold); font-family: ui-monospace, monospace; }
  .laser-handle {
    position: absolute;
    top: 0; bottom: 0;
    width: 28px; margin-left: -14px;
    cursor: ew-resize; z-index: 6; display: none;
  }
  .laser-knob {
    position: absolute; top: 50%; left: 50%;
    transform: translate(-50%, -50%);
    width: 28px; height: 46px; border-radius: 14px;
    background: rgba(10, 16, 30, 0.92);
    border: 2px solid var(--gold);
    display: flex; align-items: center; justify-content: center;
    color: var(--gold); font-size: 12px; font-weight: 900;
    box-shadow: 0 0 16px rgba(255, 190, 85, 0.55);
  }
</style>
</head>
<body>
<header>
  <div class="title-block">
    <h1>Twilight Lantern Bridge <span class="badge">Nano Banana 3 → HD-2D V4</span></h1>
    <div class="subtitle">1 Single 2D Image → 5 Inpainted Z-Layers + 3D Normals + Mirror Water + Volumetric Lantern Cones + Drifting Valley Mist</div>
  </div>
  <div class="btn-row">
    <button id="btnAutoExplode">Z-Explode Demo</button>
    <button id="btnResetCam">Reset Camera</button>
  </div>
</header>

<div class="stage-wrap" id="stageWrap">
  <canvas id="glCanvas" width="1280" height="720"></canvas>
  <div class="split-labels">
    <div class="pill left" id="pillLeft" style="display:none">LEFT</div>
    <div class="pill right" id="pillRight">FINAL HD-2D · Mirror Water · Lantern Cones · Drifting Mist · 3-Band Normals</div>
  </div>
  <div class="laser-handle" id="laserHandle"><div class="laser-knob">⇆</div></div>
  <div class="hint-bar">Drag Canvas: 3D Orbit · A / D: Walk Traveler · Drag ⇆ Laser: Pitfall Compare · Shift+Move: Aim Lantern</div>
</div>

<div class="controls">
  <div class="ctrl-group">
    <div class="ctrl-label"><span>Compare Mode (Left vs Final HD-2D)</span></div>
    <div class="btn-row" id="cmpBtns">
      <button data-cmp="off" class="active">Full HD-2D</button>
      <button data-cmp="pitfall1" class="warn">Pitfall #1: Raw Depth Mesh</button>
      <button data-cmp="pitfall2" class="warn">Pitfall #2: Smooth Plastic</button>
      <button data-cmp="flat">Flat 2D Original</button>
      <button data-cmp="normal">NB3 3D Normals</button>
      <button data-cmp="depth">Smoothed Depth</button>
    </div>
  </div>

  <div class="ctrl-group">
    <div class="ctrl-label"><span>3D Z-Axis Layer Explode</span><span class="val" id="valExplode">100%</span></div>
    <input type="range" id="slExplode" min="0" max="100" value="100" />
    <div class="btn-row">
      <button id="btnFrames">Layer Frames: OFF</button>
      <button id="btnDof" class="active">Tilt-Shift DoF: ON</button>
      <button id="btnAutoWalk" class="active">Auto-Patrol: ON</button>
    </div>
  </div>

  <div class="ctrl-group">
    <div class="ctrl-label"><span>3D Orbit Yaw</span><span class="val" id="valYaw">0.0°</span></div>
    <input type="range" id="slYaw" min="-24" max="24" step="0.5" value="0" />
    <div class="ctrl-label"><span>Lantern Light Power</span><span class="val" id="valLight">1.55</span></div>
    <input type="range" id="slLight" min="0.4" max="2.4" step="0.05" value="1.55" />
  </div>
</div>

<script>
const ASSETS = __ASSETS_JSON__;

(function() {
  const canvas = document.getElementById("glCanvas");
  const gl = canvas.getContext("webgl2", { antialias: false, alpha: false, preserveDrawingBuffer: false });
  if (!gl) { alert("WebGL2 is required."); return; }

  const NW = 1280, NH = 720, FOV_DEG = 38.0, CAM_BASE_Z = 10.0;
  const LAYER_SPECS = [
    { key: "L0", z: -5.2, haze: 0.22, sway: 0.0,   frame: [0.32, 0.62, 1.0] },
    { key: "L1", z: -2.2, haze: 0.14, sway: 0.0,   frame: [0.28, 0.85, 1.0] },
    { key: "L2", z:  0.0, haze: 0.00, sway: 0.0,   frame: [1.00, 0.78, 0.30] },
    { key: "L3", z: 0.95, haze: 0.00, sway: 0.0,   frame: [1.00, 0.56, 0.24] },
    { key: "L4", z: 2.15, haze: 0.00, sway: 0.045, frame: [0.42, 0.96, 0.72] },
  ];

  function mat4Perspective(fovRad, aspect, near, far) {
    const f = 1.0 / Math.tan(fovRad * 0.5), nf = 1.0 / (near - far);
    return new Float32Array([f/aspect,0,0,0, 0,f,0,0, 0,0,(far+near)*nf,-1, 0,0,(2*far*near)*nf,0]);
  }
  function mat4LookAt(eye, center, up) {
    let zx=eye[0]-center[0], zy=eye[1]-center[1], zz=eye[2]-center[2];
    let zl=Math.hypot(zx,zy,zz)||1; zx/=zl; zy/=zl; zz/=zl;
    let xx=up[1]*zz-up[2]*zy, xy=up[2]*zx-up[0]*zz, xz=up[0]*zy-up[1]*zx;
    let xl=Math.hypot(xx,xy,xz)||1; xx/=xl; xy/=xl; xz/=xl;
    let yx=zy*xz-zz*xy, yy=zz*xx-zx*xz, yz=zx*xy-zy*xx;
    return new Float32Array([xx,yx,zx,0, xy,yy,zy,0, xz,yz,zz,0, -(xx*eye[0]+xy*eye[1]+xz*eye[2]), -(yx*eye[0]+yy*eye[1]+yz*eye[2]), -(zx*eye[0]+zy*eye[1]+zz*eye[2]), 1]);
  }
  function mat4Mul(a, b) {
    const o = new Float32Array(16);
    for (let c=0;c<4;c++) for (let r=0;r<4;r++) o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];
    return o;
  }
  function projectPoint(vp, p) {
    const x=vp[0]*p[0]+vp[4]*p[1]+vp[8]*p[2]+vp[12];
    const y=vp[1]*p[0]+vp[5]*p[1]+vp[9]*p[2]+vp[13];
    const w=vp[3]*p[0]+vp[7]*p[1]+vp[11]*p[2]+vp[15];
    return [(x/w)*0.5+0.5, 0.5-(y/w)*0.5];
  }
  function compile(type, src) {
    const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { console.error(gl.getShaderInfoLog(s)); throw new Error("shader"); }
    return s;
  }
  function makeProg(vs, fs) {
    const p = gl.createProgram(); gl.attachShader(p, compile(gl.VERTEX_SHADER, vs)); gl.attachShader(p, compile(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) { console.error(gl.getProgramInfoLog(p)); throw new Error("link"); }
    return p;
  }

  const SIMPLE_VS = `#version 300 es
  layout(location=0) in vec2 aPos;
  layout(location=1) in vec2 aUv;
  uniform mat4 uVP;
  uniform vec3 uTranslate;
  uniform vec2 uScale;
  uniform float uTime;
  uniform float uSwayAmp;
  out vec2 vUv;
  out vec3 vWorldPos;
  void main() {
    vec3 pos = vec3(aPos.x * uScale.x, aPos.y * uScale.y, 0.0) + uTranslate;
    if (uSwayAmp > 0.0001) {
      pos.x += sin(uTime * 1.8 + aUv.x * 6.5) * uSwayAmp * (1.0 - aUv.y);
      pos.y += cos(uTime * 1.4 + aUv.x * 4.8) * uSwayAmp * 0.32 * (1.0 - aUv.y);
    }
    vUv = aUv; vWorldPos = pos;
    gl_Position = uVP * vec4(pos, 1.0);
  }`;

  const SHARP_GLSL = `
  vec4 sampleSharpRGBA(sampler2D tex, vec2 uv) {
    vec2 ts = vec2(640.0, 360.0), inv = vec2(1.0/640.0, 1.0/360.0);
    vec2 tc = uv * ts - 0.5, i = floor(tc), f = tc - i;
    vec2 w = clamp((f - 0.5) / max(fwidth(tc), vec2(0.001)) + 0.5, 0.0, 1.0);
    vec4 c00 = texture(tex, clamp((i + vec2(0.5,0.5)) * inv, vec2(0.0005), vec2(0.9995)));
    vec4 c10 = texture(tex, clamp((i + vec2(1.5,0.5)) * inv, vec2(0.0005), vec2(0.9995)));
    vec4 c01 = texture(tex, clamp((i + vec2(0.5,1.5)) * inv, vec2(0.0005), vec2(0.9995)));
    vec4 c11 = texture(tex, clamp((i + vec2(1.5,1.5)) * inv, vec2(0.0005), vec2(0.9995)));
    float w00=(1.0-w.x)*(1.0-w.y), w10=w.x*(1.0-w.y), w01=(1.0-w.x)*w.y, w11=w.x*w.y;
    float a = c00.a*w00 + c10.a*w10 + c01.a*w01 + c11.a*w11;
    vec3 rgb = c00.rgb*(c00.a*w00) + c10.rgb*(c10.a*w10) + c01.rgb*(c01.a*w01) + c11.rgb*(c11.a*w11);
    return vec4(a > 0.001 ? rgb / a : c00.rgb, a);
  }
  vec3 sampleSharpRGB(sampler2D tex, vec2 uv) {
    vec2 ts = vec2(640.0, 360.0), inv = vec2(1.0/640.0, 1.0/360.0);
    vec2 tc = uv * ts - 0.5, i = floor(tc), f = tc - i;
    vec2 w = clamp((f - 0.5) / max(fwidth(tc), vec2(0.001)) + 0.5, 0.0, 1.0);
    vec3 c00 = texture(tex, clamp((i + vec2(0.5,0.5)) * inv, vec2(0.0005), vec2(0.9995))).rgb;
    vec3 c10 = texture(tex, clamp((i + vec2(1.5,0.5)) * inv, vec2(0.0005), vec2(0.9995))).rgb;
    vec3 c01 = texture(tex, clamp((i + vec2(0.5,1.5)) * inv, vec2(0.0005), vec2(0.9995))).rgb;
    vec3 c11 = texture(tex, clamp((i + vec2(1.5,1.5)) * inv, vec2(0.0005), vec2(0.9995))).rgb;
    return mix(mix(c00, c10, w.x), mix(c01, c11, w.x), w.y);
  }`;

  const LAYER_FS = `#version 300 es
  precision highp float;
  in vec2 vUv; in vec3 vWorldPos; out vec4 fragColor;
  uniform sampler2D uAlb, uNrmPix, uNrmSmooth, uEmi, uDep, uNoise;
  uniform int uMode;
  uniform float uLayerId, uTime, uHaze, uFrameAlpha, uHeroPower, uHeroVis;
  uniform vec3 uFrameCol, uHeroLight, uHeroFeet, uCamPos, uBrazierPos;
  ${SHARP_GLSL}
  float quant3(float ndl) { return 0.08 + 0.42 * smoothstep(0.19, 0.25, ndl) + 0.50 * smoothstep(0.53, 0.59, ndl); }
  float smoothBands(float x, float b) { float s = clamp(x, 0.0, 1.0) * b; return (floor(s) + smoothstep(0.32, 0.68, fract(s))) / b; }
  vec3 pt3Band(vec3 wp, vec3 N, vec3 lp, vec3 col, float rad, float pwr) {
    vec3 d = lp - wp;
    float att = clamp(1.0 - length(vec3(d.x, d.y, d.z * 0.65)) / rad, 0.0, 1.0);
    float aq = smoothBands(att * att, 6.0);
    vec3 L = normalize(vec3(d.x, d.y, max(d.z, 0.32)));
    return col * quant3(max(dot(N, L), 0.0)) * aq * pwr;
  }
  vec3 ptPlastic(vec3 wp, vec3 N, vec3 V, vec3 lp, vec3 col, float rad, float pwr) {
    vec3 d = lp - wp;
    float att = pow(clamp(1.0 - length(d) / rad, 0.0, 1.0), 1.45);
    vec3 L = normalize(vec3(d.x, d.y, max(d.z, 0.28)));
    vec3 H = normalize(L + V);
    return (col * max(dot(N, L), 0.0) * 0.78 + vec3(0.95, 0.90, 0.85) * pow(max(dot(N, H), 0.0), 10.0) * 1.40) * att * pwr;
  }
  void main() {
    vec2 uv = vUv;
    float fjordBlend = (uLayerId < 0.5) ? smoothstep(0.492, 0.578, uv.y) : 0.0;
    vec4 alb = sampleSharpRGBA(uAlb, uv);
    float bd = min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y) * (9.0 / 16.0));
    bool isFrame = (uFrameAlpha > 0.01) && (bd < 0.0046);
    if (alb.a < 0.5 && !isFrame) discard;

    vec3 col = alb.rgb;
    if (uMode == 3) col = sampleSharpRGB(uNrmPix, uv);
    else if (uMode == 4) col = mix(vec3(0.05, 0.08, 0.16), vec3(0.88, 0.96, 1.0), sampleSharpRGB(uDep, uv).r);
    else if (uMode == 0) col = alb.rgb;
    else if (uMode == 1) {
      vec3 nr = texture(uNrmSmooth, uv).rgb * 2.0 - 1.0;
      vec3 N = normalize(vec3(nr.x, nr.y, max(nr.z, 0.18)));
      vec3 V = normalize(uCamPos - vWorldPos);
      float fl = 0.96 + 0.04 * sin(uTime * 7.3);
      vec3 lit = alb.rgb * vec3(0.32, 0.34, 0.42);
      vec3 md = normalize(vec3(0.42, 0.74, 0.52)); vec3 Hm = normalize(md + V);
      lit += alb.rgb * vec3(0.46, 0.56, 0.78) * max(dot(N, md), 0.0) * 0.65 + vec3(0.78, 0.86, 0.98) * pow(max(dot(N, Hm), 0.0), 9.0) * 0.72;
      lit += ptPlastic(vWorldPos, N, V, uHeroLight, alb.rgb * vec3(1.15, 0.82, 0.44), 4.0, uHeroPower * fl);
      lit += ptPlastic(vWorldPos, N, V, vec3(-2.697, 0.172, 0.22), alb.rgb * vec3(1.0, 0.72, 0.36), 2.8, 0.95 * fl);
      lit += ptPlastic(vWorldPos, N, V, vec3(-0.019, 0.172, 0.22), alb.rgb * vec3(1.0, 0.72, 0.36), 2.8, 0.95 * fl);
      lit += ptPlastic(vWorldPos, N, V, vec3( 2.678, 0.172, 0.22), alb.rgb * vec3(1.0, 0.72, 0.36), 2.8, 0.95 * fl);
      lit += ptPlastic(vWorldPos, N, V, uBrazierPos, alb.rgb * vec3(1.0, 0.58, 0.25), 2.4, 0.95);
      col = mix(lit, vec3(dot(lit, vec3(0.299, 0.587, 0.114))), 0.18);
    } else {
      vec3 nr = sampleSharpRGB(uNrmPix, uv) * 2.0 - 1.0;
      vec3 N = normalize(vec3(nr.x, nr.y, max(nr.z, 0.20)));
      float emi = sampleSharpRGB(uEmi, uv).r;
      float fh = 0.96 + 0.024 * sin(uTime * 7.1) + 0.014 * sin(uTime * 13.7 + 1.3);
      float fl0 = 0.97 + 0.018 * sin(uTime * 4.3 + 0.2) + 0.010 * sin(uTime * 9.7);
      float fl1 = 0.97 + 0.018 * sin(uTime * 4.9 + 2.1) + 0.010 * sin(uTime * 8.9);
      float fl2 = 0.97 + 0.018 * sin(uTime * 4.1 + 4.0) + 0.010 * sin(uTime * 10.3);
      float fb = 0.94 + 0.030 * sin(uTime * 7.9 + 0.6) + 0.018 * sin(uTime * 14.3 + 2.1) + 0.012 * sin(uTime * 22.1);
      bool isSky = (uLayerId < 0.5) && (uv.y < 0.36) && (texture(uDep, uv).r < 0.06);

      if (!isSky) {
        vec3 amb = vec3(0.19, 0.25, 0.42);
        if (uLayerId < 0.5) amb = vec3(0.32, 0.40, 0.62);
        else if (uLayerId < 1.5) amb = vec3(0.24, 0.30, 0.48);
        else if (uLayerId > 3.5) amb = vec3(0.16, 0.22, 0.36);

        vec3 mdir = normalize(vec3(0.46, 0.76, 0.46));
        float mndl = max(dot(N, mdir), 0.0);
        vec3 mTerm = vec3(0.34, 0.50, 0.82) * quant3(mndl) + vec3(0.18, 0.28, 0.46) * smoothstep(0.67, 0.73, mndl);
        vec3 hTerm = uHeroVis > 0.5 ? pt3Band(vWorldPos, N, uHeroLight, vec3(1.22, 0.78, 0.28), 3.10, uHeroPower * fh) : vec3(0.0);
        vec3 lTerm = vec3(0.0);
        if (uLayerId >= 1.5) {
          lTerm += pt3Band(vWorldPos, N, vec3(-2.697, 0.172, 0.22), vec3(1.38, 0.86, 0.28), 2.50, 1.15 * fl0);
          lTerm += pt3Band(vWorldPos, N, vec3(-0.019, 0.172, 0.22), vec3(1.38, 0.86, 0.28), 2.50, 1.15 * fl1);
          lTerm += pt3Band(vWorldPos, N, vec3( 2.678, 0.172, 0.22), vec3(1.38, 0.86, 0.28), 2.50, 1.15 * fl2);
          lTerm += pt3Band(vWorldPos, N, uBrazierPos, vec3(1.42, 0.62, 0.18), 2.70, 1.24 * fb);
        }
        if (uLayerId > 0.5 && uLayerId < 1.5) {
          vec2 wpts[5] = vec2[5](vec2(0.185,0.420),vec2(0.125,0.440),vec2(0.360,0.425),vec2(0.472,0.442),vec2(0.775,0.375));
          for (int i=0;i<5;i++) {
            vec2 dw = (uv - wpts[i]) * vec2(16.0/9.0, 1.0);
            lTerm += vec3(1.05, 0.64, 0.24) * smoothBands(exp(-dot(dw, dw) * 34.0), 5.0) * 0.62;
          }
        }
        vec3 lsum = amb + mTerm + hTerm + lTerm;
        col = alb.rgb * (lsum / (1.0 + max(lsum - vec3(1.20), vec3(0.0)) * 0.68));

        if (uLayerId > 1.5 && uLayerId < 2.5 && uHeroVis > 0.5 && uv.y > 0.620 && uv.y < 0.680) {
          vec2 df = vec2((vWorldPos.x - uHeroFeet.x) / 0.46, (vWorldPos.y - (uHeroFeet.y + 0.045)) / 0.115);
          float csh = 1.0 - smoothstep(0.35, 1.0, length(df));
          float nlx = -0.019;
          if (abs(uHeroFeet.x - (-2.697)) < abs(uHeroFeet.x - nlx)) nlx = -2.697;
          if (abs(uHeroFeet.x -   2.678)  < abs(uHeroFeet.x - nlx)) nlx =  2.678;
          float px_sh = clamp((uHeroFeet.x - nlx) * 0.42, -0.95, 0.95);
          vec2 sc = vec2(uHeroFeet.x + px_sh * 0.75, uHeroFeet.y + 0.075);
          vec2 dc = vec2((vWorldPos.x - sc.x) / (0.52 + abs(px_sh) * 0.72), (vWorldPos.y - sc.y) / 0.145);
          float dsh = 1.0 - smoothstep(0.22, 1.0, length(dc));
          float shq = smoothBands(clamp(max(csh * 0.92, dsh * 0.68), 0.0, 0.92), 3.0);
          col = mix(col, vec3(0.05, 0.08, 0.18), shq * 0.78);
        }

        if (uHaze > 0.001) {
          float sp = mix(0.55, 1.0, smoothstep(0.06, 0.36, dot(col, vec3(0.299, 0.587, 0.114))));
          col = mix(col, vec3(0.08, 0.13, 0.25), uHaze * clamp((1.0 - uv.y) * 0.55 + 0.45, 0.0, 1.0) * sp);
        }

        if (fjordBlend > 0.001) {
          float tw = uTime * 0.90;
          vec3 ns1 = texture(uNoise, vec2(uv.x * 2.4 + tw * 0.045, uv.y * 6.5 - tw * 0.090)).rgb;
          vec3 ns2 = texture(uNoise, vec2(uv.x * 4.2 - tw * 0.032, uv.y * 10.5 + tw * 0.065)).rgb;
          float wn = ns1.r * 0.58 + ns2.g * 0.42;
          float dxu = ((ns1.g - 0.5) * 1.3 + (ns2.r - 0.5) * 0.9) * (2.6 / 640.0) * fjordBlend;
          vec2 wuv = clamp(uv + vec2(dxu, 0.0), vec2(0.002), vec2(0.998));
          float dg = smoothstep(0.50, 0.80, uv.y);
          vec3 w = sampleSharpRGB(uAlb, wuv) * mix(vec3(0.54, 0.64, 0.86), vec3(0.38, 0.46, 0.70), dg);
          w *= mix(1.0, 0.78, smoothstep(0.45, 0.20, wn) * dg);
          w += vec3(0.20, 0.34, 0.56) * smoothstep(0.60, 0.78, wn) * 0.32 * fjordBlend;
          float dxm = abs(uv.x - 0.648 + (ns1.g - 0.5) * 0.024);
          float mtr = exp(-dxm * dxm * 185.0) * smoothstep(0.50, 0.72, uv.y) * smoothstep(0.98, 0.72, uv.y);
          w += vec3(0.78, 0.90, 1.0) * mtr * (0.24 + 0.76 * smoothstep(0.42, 0.74, wn)) * 0.68;
          col = mix(col, w, fjordBlend);
        }
      }
      if (emi > 0.05) col = mix(col, max(alb.rgb * 1.55, vec3(1.0, 0.84, 0.44) * (0.90 + 0.30 * emi)), clamp(emi * 1.25, 0.0, 1.0));
      if (isSky) {
        vec2 dm = (uv - vec2(0.650, 0.142)) * vec2(16.0/9.0, 1.0);
        col += vec3(0.54, 0.70, 0.96) * exp(-dot(dm, dm) * 24.0) * 0.36;
      }
    }
    if (isFrame) col = alb.a < 0.5 ? uFrameCol * (0.75 + 0.25 * sin(uTime * 4.0 + uv.x * 12.0)) : mix(col, uFrameCol, uFrameAlpha);
    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }`;

  const REFL_FS = `#version 300 es
  precision highp float;
  in vec2 vUv; out vec4 fragColor;
  uniform sampler2D uSrcCol, uSrcEmi, uHeroCol, uNoise;
  uniform int uKind, uHeroFrame;
  uniform float uTime, uHeroU, uHeroDir, uHeroVis;
  void main() {
    vec2 uv = vUv; vec2 px = uv * vec2(640.0, 360.0);
    float tq = uTime * 0.90;
    vec3 ns1 = texture(uNoise, vec2(uv.x * 2.4 + tq * 0.045, uv.y * 6.5 - tq * 0.090)).rgb;
    vec3 ns2 = texture(uNoise, vec2(uv.x * 4.2 - tq * 0.032, uv.y * 10.5 + tq * 0.065)).rgb;
    float wh = ns1.r * 0.58 + ns2.g * 0.42;
    float wdx = (ns1.g - 0.5) * 1.3 + (ns2.r - 0.5) * 0.9;
    float shim = mix(0.64, 1.12, smoothstep(0.30, 0.74, wh));

    if (uKind == 0) {
      float sy = 197.0, sf = 1.0;
      if (px.x < 308.0) {
        if (px.x < 125.0) sy = mix(277.0, 231.0, px.x / 125.0);
        else if (px.x < 182.0) sy = mix(231.0, 214.0, (px.x - 125.0) / 57.0);
        else if (px.x < 242.0) sy = mix(214.0, 204.0, (px.x - 182.0) / 60.0);
        else sy = mix(204.0, 196.0, (px.x - 242.0) / 66.0);
        sf = smoothstep(308.0, 297.0, px.x);
      } else if (px.x >= 372.0) { sy = mix(193.0, 206.0, clamp((px.x - 372.0) / 268.0, 0.0, 1.0)); sf = smoothstep(372.0, 386.0, px.x); }
      else discard;
      float below = px.y - sy;
      if (below <= 0.0 || below > 136.0) discard;
      float dx = wdx * clamp(below / 20.0, 0.30, 1.0) * 3.0;
      float dy = (ns2.b - 0.5) * 2.0;
      vec2 ruv = clamp(vec2((px.x + dx)/640.0, (sy - below * 0.88 + dy)/360.0), vec2(0.002), vec2(0.998));
      vec4 rc = texture(uSrcCol, ruv); if (rc.a < 0.5) discard;
      float re = texture(uSrcEmi, ruv).r;
      float fade = smoothstep(132.0, 6.0, below) * smoothstep(0.0, 3.5, below) * sf;
      vec3 col = mix(rc.rgb * vec3(0.42, 0.54, 0.78) * shim, vec3(1.0, 0.78, 0.32) * (1.28 * shim), clamp(re * 1.45, 0.0, 1.0));
      if (below < 3.0) col = mix(col, vec3(0.56, 0.72, 0.92), smoothstep(0.48, 0.68, wh) * 0.42 * sf);
      fragColor = vec4(clamp(col, 0.0, 1.0), clamp(fade * (0.48 + 0.40 * re), 0.0, 0.86));
    } else {
      if (px.y < 268.0) discard;
      float below = px.y - 268.0;
      float dx = wdx * clamp(below / 26.0, 0.35, 1.0) * 3.5;
      float dy = (ns2.b - 0.5) * 2.2;
      vec3 oc = vec3(0.0); float oa = 0.0;
      vec2 ruv = clamp(vec2((px.x + dx)/640.0, (316.0 - max(0.0, px.y - 262.0) * 0.90 + dy)/360.0), vec2(0.002), vec2(0.998));
      vec4 bc = texture(uSrcCol, ruv);
      if (bc.a > 0.5) { oc = bc.rgb * vec3(0.28, 0.36, 0.56) * shim; oa = 0.68 * smoothstep(360.0, 276.0, px.y); }
      if (uHeroVis > 0.5) {
        float hxr = (px.x + dx * 1.25 - uHeroU * 640.0) / 62.0 + 0.5;
        float hyr = 1.0 - (px.y - 294.0) / 56.0;
        if (hxr > 0.0 && hxr < 1.0 && hyr > 0.0 && hyr < 1.0) {
          vec4 hc = texture(uHeroCol, vec2((float(uHeroFrame) + (uHeroDir < 0.0 ? 1.0 - hxr : hxr)) * 0.25, hyr));
          if (hc.a > 0.5) { oc = mix(oc, hc.rgb * vec3(0.38, 0.48, 0.70) * shim, 0.62); oa = max(oa, 0.56 * smoothstep(355.0, 298.0, px.y)); }
        }
        float dl = abs(uv.x - (uHeroU + 0.030 * uHeroDir) + wdx * 0.016);
        float hs = exp(-dl * dl * 460.0) * smoothstep(0.74, 0.84, uv.y) * smoothstep(1.0, 0.80, uv.y) * (0.28 + 0.72 * smoothstep(0.34, 0.72, wh));
        if (hs > 0.03) { oc = mix(oc, vec3(1.0, 0.78, 0.34) * 1.18, clamp(hs * 1.35, 0.0, 0.92)); oa = max(oa, clamp(hs * 0.95, 0.0, 0.88)); }
      }
      float lus[3] = float[3](0.280, 0.498, 0.719);
      for (int i=0;i<3;i++) {
        float dl = abs(uv.x - lus[i] + wdx * 0.014);
        float ls = exp(-dl * dl * 720.0) * smoothstep(0.74, 0.86, uv.y) * smoothstep(1.0, 0.82, uv.y) * (0.24 + 0.76 * smoothstep(0.36, 0.72, wh));
        if (ls > 0.03) { oc = mix(oc, vec3(1.0, 0.72, 0.26) * 1.14, clamp(ls * 1.25, 0.0, 0.90)); oa = max(oa, clamp(ls * 0.85, 0.0, 0.82)); }
      }
      float db = abs(uv.x - 0.215 + wdx * 0.016);
      float bs = exp(-db * db * 340.0) * smoothstep(0.78, 0.94, uv.y) * (0.35 + 0.65 * smoothstep(0.38, 0.70, wh));
      if (bs > 0.03) { oc = mix(oc, vec3(1.0, 0.50, 0.16), clamp(bs * 1.2, 0.0, 0.88)); oa = max(oa, clamp(bs * 0.82, 0.0, 0.80)); }
      if (oa < 0.02) discard;
      fragColor = vec4(clamp(oc, 0.0, 1.0), oa);
    }
  }`;

  const MIST_FS = `#version 300 es
  precision highp float;
  in vec2 vUv; out vec4 fragColor;
  uniform sampler2D uNoise;
  uniform float uTime, uSpeed, uYTop, uYBot, uOpacity, uWarmBoost, uSeed;
  uniform vec3 uMistCol;
  void main() {
    vec2 suv = vUv;
    if (suv.y < uYTop || suv.y > uYBot) discard;
    float vy = (suv.y - uYTop) / max(0.001, uYBot - uYTop);
    float env = pow(clamp(sin(vy * 3.14159265), 0.0, 1.0), 1.15) * smoothstep(0.0, 0.08, suv.x) * smoothstep(1.0, 0.92, suv.x);
    float n2 = texture(uNoise, vec2(suv.x * 1.4 - uTime * (uSpeed * 0.65) + uSeed, suv.y * 2.2 + uTime * 0.006)).g;
    float n1 = texture(uNoise, vec2(suv.x * 2.1 - uTime * uSpeed + n2 * 0.08 + uSeed * 1.7, suv.y * 3.0 + n2 * 0.06)).r;
    float w = smoothstep(0.30, 0.78, n1 * 0.68 + n2 * 0.32) * env;
    if (w < 0.02) discard;
    vec3 col = mix(uMistCol, vec3(0.68, 0.82, 1.0), exp(-pow((suv.x - 0.58) * 2.8, 2.0)) * 0.45);
    if (uWarmBoost > 0.01) {
      float ln = exp(-pow((suv.x - 0.280)*8.5, 2.0)) + exp(-pow((suv.x - 0.498)*8.5, 2.0)) + exp(-pow((suv.x - 0.719)*8.5, 2.0));
      col = mix(col, vec3(1.0, 0.72, 0.34), clamp(ln * uWarmBoost, 0.0, 0.55));
    }
    fragColor = vec4(col, w * uOpacity);
  }`;

  const CONES_FS = `#version 300 es
  precision highp float;
  in vec2 vUv; out vec4 fragColor;
  uniform float uTime;
  void main() {
    vec2 uv = vUv;
    vec3 acc = vec3(0.0);
    float lxs[3] = float[3](0.280, 0.498, 0.719);
    for (int i=0;i<3;i++) {
      float fl = 0.97 + 0.020 * sin(uTime * (4.3 + float(i) * 0.7) + float(i) * 1.9) + 0.010 * sin(uTime * 9.3 + float(i));
      vec2 dv = (uv - vec2(lxs[i], 0.470)) * vec2(16.0/9.0, 1.0);
      float halo = exp(-dot(dv, dv) * 56.0) * 0.48 + exp(-dot(dv, dv) * 260.0) * 0.42;
      float cy = uv.y - 0.468; float cone = 0.0;
      if (cy > 0.0 && cy < 0.240) {
        float dx = abs(uv.x - lxs[i]) / (0.012 + cy * 0.30);
        if (dx < 1.0) cone = pow(1.0 - dx, 1.35) * smoothstep(0.0, 0.028, cy) * smoothstep(0.240, 0.045, cy) * 0.56;
      }
      acc += vec3(1.0, 0.70, 0.26) * clamp(halo + cone, 0.0, 1.0) * 0.38 * fl;
    }
    vec2 db = (uv - vec2(0.194, 0.758)) * vec2(16.0/9.0, 1.0);
    float fb = 0.94 + 0.028 * sin(uTime * 7.9 + 0.4) + 0.018 * sin(uTime * 14.7 + 2.0);
    float br = exp(-dot(db, db) * 48.0) * 0.48 + exp(-dot(db, db) * 210.0) * 0.42;
    acc += vec3(1.0, 0.50, 0.14) * clamp(br, 0.0, 1.0) * 0.36 * fb;
    if (max(acc.r, max(acc.g, acc.b)) < 0.004) discard;
    fragColor = vec4(acc, 1.0);
  }`;

  const HERO_FS = `#version 300 es
  precision highp float;
  in vec2 vUv; in vec3 vWorldPos; out vec4 fragColor;
  uniform sampler2D uCol, uNrm, uEmi;
  uniform int uFrame, uMode; uniform float uFacing, uTime;
  vec4 sampleSharpCell(sampler2D tex, vec2 cuv, int fi) {
    vec2 tc = cuv * 64.0 - 0.5, i = floor(tc), f = tc - i;
    vec2 w = clamp((f - 0.5) / max(fwidth(tc), vec2(0.001)) + 0.5, 0.0, 1.0);
    float x0 = clamp(i.x, 0.0, 63.0), x1 = clamp(i.x + 1.0, 0.0, 63.0);
    float y0 = clamp(i.y, 0.0, 63.0), y1 = clamp(i.y + 1.0, 0.0, 63.0);
    float xo = float(fi) * 64.0; vec2 inv = vec2(1.0/256.0, 1.0/64.0);
    vec4 c00 = texture(tex, vec2(xo + x0 + 0.5, y0 + 0.5) * inv);
    vec4 c10 = texture(tex, vec2(xo + x1 + 0.5, y0 + 0.5) * inv);
    vec4 c01 = texture(tex, vec2(xo + x0 + 0.5, y1 + 0.5) * inv);
    vec4 c11 = texture(tex, vec2(xo + x1 + 0.5, y1 + 0.5) * inv);
    float w00=(1.0-w.x)*(1.0-w.y), w10=w.x*(1.0-w.y), w01=(1.0-w.x)*w.y, w11=w.x*w.y;
    float a = c00.a*w00 + c10.a*w10 + c01.a*w01 + c11.a*w11;
    vec3 rgb = c00.rgb*(c00.a*w00) + c10.rgb*(c10.a*w10) + c01.rgb*(c01.a*w01) + c11.rgb*(c11.a*w11);
    return vec4(a > 0.001 ? rgb / a : c00.rgb, a);
  }
  void main() {
    vec2 cuv = vUv; if (uFacing < 0.0) cuv.x = 1.0 - cuv.x;
    vec4 alb = sampleSharpCell(uCol, cuv, uFrame); if (alb.a < 0.5) discard;
    vec3 nr = sampleSharpCell(uNrm, cuv, uFrame).rgb * 2.0 - 1.0; if (uFacing < 0.0) nr.x = -nr.x;
    vec3 N = normalize(vec3(nr.x, nr.y, max(nr.z, 0.25)));
    vec4 emi = sampleSharpCell(uEmi, cuv, uFrame);
    if (uMode == 3) { fragColor = vec4(N * 0.5 + 0.5, 1.0); return; }
    if (uMode == 4) { fragColor = vec4(0.78, 0.86, 0.94, 1.0); return; }
    if (uMode == 0) { fragColor = vec4(alb.rgb, 1.0); return; }
    float fl = 0.96 + 0.025 * sin(uTime * 7.1) + 0.015 * sin(uTime * 13.7 + 1.1);
    float mb = 0.10 + 0.24 * smoothstep(0.48, 0.56, max(dot(N, normalize(vec3(0.46, 0.76, 0.46))), 0.0));
    float hndl = max(dot(N, normalize(vec3(0.85 * uFacing, -0.18, 0.48))), 0.0);
    float hb = 0.06 + 0.26 * smoothstep(0.19, 0.25, hndl) + 0.26 * smoothstep(0.55, 0.61, hndl);
    float lb = 0.0;
    vec3 ls[3] = vec3[3](vec3(-2.697,0.172,0.22), vec3(-0.019,0.172,0.22), vec3(2.678,0.172,0.22));
    for (int i=0;i<3;i++) {
      vec3 d = ls[i] - vWorldPos;
      float att = clamp(1.0 - length(d.xy) / 2.1, 0.0, 1.0);
      lb += att * att * (0.14 + 0.32 * smoothstep(0.31, 0.39, max(dot(N, normalize(vec3(d.x, d.y, 0.5))), 0.0)));
    }
    vec3 col = alb.rgb * (vec3(0.40,0.45,0.62) + vec3(0.28,0.42,0.68)*mb + vec3(0.92,0.64,0.28)*hb*fl + vec3(0.95,0.68,0.30)*lb);
    col = col / (1.0 + max(col - vec3(0.82), vec3(0.0)) * 0.85);
    if (emi.a > 0.5) col = vec3(1.0, 0.90, 0.52) * 1.08 * fl;
    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }`;

  const PF_VS = `#version 300 es
  layout(location=0) in vec2 aPos; layout(location=1) in vec2 aUv;
  uniform mat4 uVP; uniform vec2 uScale; uniform sampler2D uRawDep; uniform float uDisp;
  out vec2 vUv;
  void main() {
    float d = texture(uRawDep, aUv).r;
    vUv = aUv;
    gl_Position = uVP * vec4(aPos.x * uScale.x, aPos.y * uScale.y, (d - 0.62) * uDisp, 1.0);
  }`;
  const PF_FS = `#version 300 es
  precision highp float; in vec2 vUv; out vec4 fragColor; uniform sampler2D uAlb;
  void main() { fragColor = vec4(texture(uAlb, vUv).rgb, 1.0); }`;

  const POST_VS = `#version 300 es
  layout(location=0) in vec2 aPos; out vec2 vUv;
  void main() { vUv = vec2(aPos.x * 0.5 + 0.5, 0.5 - aPos.y * 0.5); gl_Position = vec4(aPos, 0.0, 1.0); }`;
  const POST_FS = `#version 300 es
  precision highp float; in vec2 vUv; out vec4 fragColor;
  uniform sampler2D uMain, uAlt;
  uniform float uTime, uDof, uBloom, uSplitX;
  uniform vec2 uHeroUv; uniform vec3 uLaserCol;
  float hash12(vec2 p) { vec3 p3=fract(vec3(p.xyx)*0.1031); p3+=dot(p3,p3.yzx+33.33); return fract((p3.x+p3.y)*p3.z); }
  vec3 sMain(vec2 uv) { return texture(uMain, vec2(uv.x, 1.0 - uv.y)).rgb; }
  vec3 sAlt(vec2 uv)  { return texture(uAlt,  vec2(uv.x, 1.0 - uv.y)).rgb; }
  vec3 bExt(vec2 uv) {
    vec3 c = sMain(clamp(uv, 0.0, 1.0));
    float m = smoothstep(0.82, 0.99, max(dot(c, vec3(0.299,0.587,0.114)), max(c.r, max(c.g, c.b))*0.94));
    return c * m * (0.72 + 0.48 * clamp(c.r - c.b, 0.0, 1.0));
  }
  void main() {
    vec2 uv = vUv; vec2 pxc = floor(uv * vec2(640.0, 360.0));
    bool useAlt = (uSplitX >= 0.0) && (uv.x < uSplitX);
    vec3 col;
    if (useAlt) {
      col = sAlt(uv);
    } else {
      col = sMain(uv);
      if (uDof > 0.01) {
        float b = max(smoothstep(0.14, 0.0, uv.y) * 0.72, smoothstep(0.86, 1.0, uv.y) * 0.88) * uDof;
        if (b > 0.02) {
          vec2 px = vec2(1.0/1280.0, 1.0/720.0) * (3.0 * b);
          col = mix(col, col*0.28 + (sMain(uv+vec2(px.x,0))+sMain(uv-vec2(px.x,0))+sMain(uv+vec2(0,px.y))+sMain(uv-vec2(0,px.y)))*0.18, b);
        }
      }
      if (uBloom > 0.01) {
        vec2 bp = vec2(2.0/640.0, 2.0/360.0);
        vec3 acc = bExt(uv)*0.22 + (bExt(uv+vec2(bp.x,0))+bExt(uv-vec2(bp.x,0))+bExt(uv+vec2(0,bp.y))+bExt(uv-vec2(0,bp.y)))*0.11
                 + (bExt(uv+vec2(bp.x*2.2,0))+bExt(uv-vec2(bp.x*2.2,0))+bExt(uv+vec2(0,bp.y*2.2))+bExt(uv-vec2(0,bp.y*2.2)))*0.08;
        col += acc * uBloom;
      }
      vec2 rel = uv - vec2(0.650, 0.140);
      if (rel.y > -0.02 && rel.y < 0.72) {
        float sc = -rel.y * 0.42, hw = 0.06 + max(0.0, rel.y) * 0.46;
        float dx = abs(rel.x - sc) / hw;
        if (dx < 1.0) {
          float ur = (rel.x - sc) / hw;
          float r1 = 0.5 + 0.5 * sin(ur * 13.5 + sin(uTime * 0.45) * 0.65);
          float r2 = 0.5 + 0.5 * sin(ur * 22.0 - uTime * 0.32 + 1.2);
          float rr = pow(1.0 - dx, 1.15) * smoothstep(-0.02, 0.10, rel.y) * smoothstep(0.72, 0.18, rel.y) * mix(0.45, 1.0, r1*0.65+r2*0.35);
          col += vec3(0.48, 0.68, 0.96) * rr * 0.22;
        }
      }
      vec2 dv = (uv - uHeroUv) * vec2(16.0/9.0, 1.0);
      float aura = exp(-dot(dv, dv) * 56.0) * 0.18 + exp(-dot(dv, dv) * 260.0) * 0.22;
      col += vec3(1.0, 0.72, 0.28) * aura * (0.96 + 0.025 * sin(uTime * 7.1) + 0.015 * sin(uTime * 13.7));
      float ts = floor(uTime * 12.0) / 12.0;
      for (int i=0;i<22;i++) {
        float fi=float(i), sx=hash12(vec2(fi,1.7)), sy=hash12(vec2(fi,4.3));
        bool isB = (i < 7);
        vec2 fp = isB
          ? vec2(0.194 + sin(ts*3.2+fi*2.1)*0.018*fract(ts*(0.3+0.18*sx)+sy) + (sx-0.5)*0.02, 0.75 - fract(ts*(0.3+0.18*sx)+sy)*0.22)
          : vec2(fract(sx + ts*0.014 + sin(ts*0.9+fi)*0.026), 0.34 + sy*0.48 + sin(ts*1.4+fi*1.7)*0.024);
        float md = abs(pxc.x - floor(fp.x*640.0)) + abs(pxc.y - floor(fp.y*360.0));
        float pul = 0.50 + 0.50 * sin(uTime * (3.5 + sx * 4.0) + fi * 3.1);
        if (md < 0.5) col = mix(col, (isB ? vec3(1.0,0.66,0.22) : vec3(1.0,0.90,0.48))*1.15, pul);
        else if (md < 1.5) col += (isB ? vec3(0.95,0.42,0.12) : vec3(0.95,0.74,0.28))*0.28*pul;
      }
      float v = smoothstep(0.42, 0.90, length((uv - 0.5) * vec2(1.0, 0.92)));
      col = mix(col, vec3(0.03, 0.05, 0.10), v * 0.28);
    }
    if (uSplitX >= 0.0) {
      float ld = abs(uv.x - uSplitX);
      col += uLaserCol * exp(-ld * 120.0) * 0.55;
      if (ld < 0.0020) col = mix(uLaserCol, vec3(1.0), 0.72);
    }
    fragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }`;

  const progLayer = makeProg(SIMPLE_VS, LAYER_FS);
  const progRefl  = makeProg(SIMPLE_VS, REFL_FS);
  const progMist  = makeProg(SIMPLE_VS, MIST_FS);
  const progCones = makeProg(SIMPLE_VS, CONES_FS);
  const progHero  = makeProg(SIMPLE_VS, HERO_FS);
  const progPf    = makeProg(PF_VS, PF_FS);
  const progPost  = makeProg(POST_VS, POST_FS);

  function makeGrid(nx, ny) {
    const verts=[], idxs=[];
    for (let j=0;j<=ny;j++) for (let i=0;i<=nx;i++) verts.push(i/nx-0.5, 0.5-j/ny, i/nx, j/ny);
    for (let j=0;j<ny;j++) for (let i=0;i<nx;i++) { const a=j*(nx+1)+i, b=a+1, c=a+nx+1, d=c+1; idxs.push(a,c,b, b,c,d); }
    const vao=gl.createVertexArray(); gl.bindVertexArray(vao);
    const vbo=gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vbo); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,16,0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1,2,gl.FLOAT,false,16,8);
    const ebo=gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ebo); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(idxs), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao, count: idxs.length };
  }
  const quadGeo = makeGrid(1,1), swayGeo = makeGrid(18,10), pfGeo = makeGrid(140,78);

  const fsVao = gl.createVertexArray(); gl.bindVertexArray(fsVao);
  const fsVbo = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, fsVbo);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, 1,1]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
  gl.bindVertexArray(null);

  function createFbo() {
    const fbo=gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    const tex=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, NW, NH, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    const rb=gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, rb);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, NW, NH);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return { fbo, tex };
  }
  const fboMain = createFbo(), fboAlt = createFbo();

  const texMap = {};
  let loaded = 0; const totalTex = Object.keys(ASSETS).length;
  function loadAllTextures(cb) {
    for (const [k, uri] of Object.entries(ASSETS)) {
      const img = new Image();
      img.onload = () => {
        const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
        const linear = (k === "raw_nrm" || k === "raw_dep" || k === "noise_256");
        const rep = (k === "noise_256") ? gl.REPEAT : gl.CLAMP_TO_EDGE;
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, linear ? gl.LINEAR : gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, linear ? gl.LINEAR : gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, rep);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, rep);
        texMap[k] = t;
        if (++loaded === totalTex) cb();
      };
      img.src = uri;
    }
  }

  const state = {
    cmp: "off", splitX: 0.5, explode: 1.0, yawDeg: 0.0, pitchDeg: -3.5, lightPower: 1.55,
    showFrames: false, dof: true, autoWalk: true, heroX: -1.4, heroDir: 1.0, keys: {},
    draggingCam: false, draggingLaser: false, lastX: 0, lastY: 0, demoExplodeT: -1,
    aimLight: false, cursorWorldX: 0, cursorWorldY: -0.5,
  };
  const CMP_META = {
    off:      { left: "", col: [0.28, 0.90, 1.0], modeAlt: 2 },
    pitfall1: { left: "PITFALL #1 · Naive Raw Depth Mesh (Flying Pixels)", col: [1.0, 0.38, 0.32], modeAlt: 10 },
    pitfall2: { left: "PITFALL #2 · Raw AI Smooth Normal (Greasy Plastic)", col: [1.0, 0.80, 0.28], modeAlt: 1 },
    flat:     { left: "INPUT · Flat Unlit 2D Concept Image", col: [0.60, 0.78, 1.0], modeAlt: 0 },
    normal:   { left: "NB3 VISION · Camera-Space 3D Surface Normals", col: [0.88, 0.48, 1.0], modeAlt: 3 },
    depth:    { left: "NB3 VISION · Bilateral-Smoothed Metric Depth", col: [0.28, 0.92, 1.0], modeAlt: 4 },
  };

  const stageWrap = document.getElementById("stageWrap");
  const laserHandle = document.getElementById("laserHandle");
  const pillLeft = document.getElementById("pillLeft");
  const slExplode = document.getElementById("slExplode"), slYaw = document.getElementById("slYaw"), slLight = document.getElementById("slLight");

  function syncUI() {
    const meta = CMP_META[state.cmp];
    laserHandle.style.display = state.cmp === "off" ? "none" : "block";
    pillLeft.style.display = state.cmp === "off" ? "none" : "block";
    if (state.cmp !== "off") { laserHandle.style.left = (state.splitX * 100) + "%"; pillLeft.textContent = meta.left; }
    slExplode.value = Math.round(state.explode * 100);
    document.getElementById("valExplode").textContent = Math.round(state.explode * 100) + "%";
    slYaw.value = state.yawDeg.toFixed(1);
    document.getElementById("valYaw").textContent = state.yawDeg.toFixed(1) + "°";
    document.getElementById("valLight").textContent = state.lightPower.toFixed(2);
  }
  document.querySelectorAll("#cmpBtns button").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#cmpBtns button").forEach(b => b.classList.remove("active"));
      btn.classList.add("active"); state.cmp = btn.dataset.cmp;
      if (state.cmp === "pitfall1" && Math.abs(state.yawDeg) < 8) state.yawDeg = 18.0;
      syncUI();
    });
  });
  slExplode.addEventListener("input", () => { state.explode = slExplode.value / 100; state.demoExplodeT = -1; syncUI(); });
  slYaw.addEventListener("input", () => { state.yawDeg = parseFloat(slYaw.value); state.demoExplodeT = -1; syncUI(); });
  slLight.addEventListener("input", () => { state.lightPower = parseFloat(slLight.value); syncUI(); });
  document.getElementById("btnFrames").addEventListener("click", (e) => { state.showFrames = !state.showFrames; e.target.textContent = "Layer Frames: " + (state.showFrames?"ON":"OFF"); e.target.classList.toggle("active", state.showFrames); });
  document.getElementById("btnDof").addEventListener("click", (e) => { state.dof = !state.dof; e.target.textContent = "Tilt-Shift DoF: " + (state.dof?"ON":"OFF"); e.target.classList.toggle("active", state.dof); });
  document.getElementById("btnAutoWalk").addEventListener("click", (e) => { state.autoWalk = !state.autoWalk; e.target.textContent = "Auto-Patrol: " + (state.autoWalk?"ON":"OFF"); e.target.classList.toggle("active", state.autoWalk); });
  document.getElementById("btnAutoExplode").addEventListener("click", () => { state.demoExplodeT = 0.0; state.showFrames = true; document.getElementById("btnFrames").textContent="Layer Frames: ON"; document.getElementById("btnFrames").classList.add("active"); });
  document.getElementById("btnResetCam").addEventListener("click", () => { state.yawDeg=0; state.pitchDeg=-3.5; state.explode=1.0; state.demoExplodeT=-1; syncUI(); });
  laserHandle.addEventListener("pointerdown", (e) => { e.stopPropagation(); state.draggingLaser = true; laserHandle.setPointerCapture(e.pointerId); });
  stageWrap.addEventListener("pointerdown", (e) => { if (!state.draggingLaser) { state.draggingCam = true; state.demoExplodeT = -1; state.lastX = e.clientX; state.lastY = e.clientY; } });
  window.addEventListener("pointermove", (e) => {
    const r = stageWrap.getBoundingClientRect();
    if (state.draggingLaser) { state.splitX = Math.max(0.04, Math.min(0.96, (e.clientX - r.left)/r.width)); syncUI(); return; }
    state.aimLight = e.shiftKey;
    if (e.shiftKey) { state.cursorWorldX = ((e.clientX-r.left)/r.width - 0.5)*11.5; state.cursorWorldY = (0.5 - (e.clientY-r.top)/r.height)*6.5; }
    if (state.draggingCam) {
      state.yawDeg = Math.max(-24, Math.min(24, state.yawDeg - (e.clientX - state.lastX)*0.14));
      state.pitchDeg = Math.max(-14, Math.min(8, state.pitchDeg - (e.clientY - state.lastY)*0.10));
      state.lastX = e.clientX; state.lastY = e.clientY; syncUI();
    }
  });
  window.addEventListener("pointerup", () => { state.draggingCam = false; state.draggingLaser = false; });
  window.addEventListener("keydown", (e) => {
    state.keys[e.code] = true;
    if (["KeyA","KeyD","ArrowLeft","ArrowRight"].includes(e.code)) { state.autoWalk=false; document.getElementById("btnAutoWalk").textContent="Auto-Patrol: OFF"; document.getElementById("btnAutoWalk").classList.remove("active"); }
  });
  window.addEventListener("keyup", (e) => { state.keys[e.code] = false; });

  function planeSizeAtZ(zVal) {
    const h = 2.0 * (CAM_BASE_Z - zVal) * Math.tan((FOV_DEG * Math.PI / 180.0) * 0.5);
    return [h * (16.0 / 9.0), h];
  }
  function bindTex(prog, name, unit, tex) {
    gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.uniform1i(gl.getUniformLocation(prog, name), unit);
  }

  function renderStage(fboObj, vpMat, camPos, mode, isPitfallMesh, withAtmo, t, heroPos, heroFeet, heroLight, walkFrame, frameAlpha) {
    gl.bindFramebuffer(gl.FRAMEBUFFER, fboObj.fbo);
    gl.viewport(0, 0, NW, NH);
    gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND);
    gl.clearColor(0.04, 0.06, 0.13, 1.0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

    if (isPitfallMesh) {
      gl.useProgram(progPf);
      gl.uniformMatrix4fv(gl.getUniformLocation(progPf, "uVP"), false, vpMat);
      const sz0 = planeSizeAtZ(0.0);
      gl.uniform2f(gl.getUniformLocation(progPf, "uScale"), sz0[0], sz0[1]);
      gl.uniform1f(gl.getUniformLocation(progPf, "uDisp"), 3.6);
      bindTex(progPf, "uAlb", 0, texMap.master_640); bindTex(progPf, "uRawDep", 1, texMap.raw_dep);
      gl.bindVertexArray(pfGeo.vao); gl.drawElements(gl.TRIANGLES, pfGeo.count, gl.UNSIGNED_INT, 0);
      gl.bindVertexArray(null); return;
    }

    const heroVis = (state.explode > 0.12 || mode !== 0) ? 1.0 : 0.0;

    // 1) Opaque Cutout Pass: 5 NB3 Layers + Hero (100% hardware Z-buffer!)
    gl.useProgram(progLayer);
    gl.uniformMatrix4fv(gl.getUniformLocation(progLayer, "uVP"), false, vpMat);
    gl.uniform1i(gl.getUniformLocation(progLayer, "uMode"), mode);
    gl.uniform1f(gl.getUniformLocation(progLayer, "uTime"), t);
    gl.uniform1f(gl.getUniformLocation(progLayer, "uHeroPower"), state.lightPower);
    gl.uniform1f(gl.getUniformLocation(progLayer, "uHeroVis"), heroVis);
    gl.uniform3fv(gl.getUniformLocation(progLayer, "uHeroLight"), heroLight);
    gl.uniform3fv(gl.getUniformLocation(progLayer, "uHeroFeet"), heroFeet);
    gl.uniform3fv(gl.getUniformLocation(progLayer, "uCamPos"), camPos);
    gl.uniform3f(gl.getUniformLocation(progLayer, "uBrazierPos"), -3.39, -1.55, 0.95 * state.explode + 0.12);
    bindTex(progLayer, "uNrmSmooth", 2, texMap.raw_nrm);
    bindTex(progLayer, "uDep", 4, texMap.smooth_dep);
    bindTex(progLayer, "uNoise", 5, texMap.noise_256);

    for (let i=0;i<LAYER_SPECS.length;i++) {
      const sp = LAYER_SPECS[i], zVal = sp.z * state.explode, sz = planeSizeAtZ(zVal);
      const ov = (i === 0 && frameAlpha < 0.01) ? 1.08 : 1.0;
      gl.uniform3f(gl.getUniformLocation(progLayer, "uTranslate"), 0, 0, zVal);
      gl.uniform2f(gl.getUniformLocation(progLayer, "uScale"), sz[0]*ov, sz[1]*ov);
      gl.uniform1f(gl.getUniformLocation(progLayer, "uLayerId"), i);
      gl.uniform1f(gl.getUniformLocation(progLayer, "uHaze"), sp.haze);
      gl.uniform1f(gl.getUniformLocation(progLayer, "uSwayAmp"), sp.sway);
      gl.uniform1f(gl.getUniformLocation(progLayer, "uFrameAlpha"), frameAlpha);
      gl.uniform3fv(gl.getUniformLocation(progLayer, "uFrameCol"), sp.frame);
      bindTex(progLayer, "uAlb", 0, texMap[sp.key+"_col"]);
      bindTex(progLayer, "uNrmPix", 1, texMap[sp.key+"_nrm"]);
      bindTex(progLayer, "uEmi", 3, texMap[sp.key+"_emi"]);
      const g = (i===4) ? swayGeo : quadGeo;
      gl.bindVertexArray(g.vao); gl.drawElements(gl.TRIANGLES, g.count, gl.UNSIGNED_INT, 0);
    }

    if (heroVis > 0.5) {
      gl.useProgram(progHero);
      gl.uniformMatrix4fv(gl.getUniformLocation(progHero, "uVP"), false, vpMat);
      gl.uniform3fv(gl.getUniformLocation(progHero, "uTranslate"), heroPos);
      gl.uniform2f(gl.getUniformLocation(progHero, "uScale"), 1.34, 1.34);
      gl.uniform1f(gl.getUniformLocation(progHero, "uSwayAmp"), 0.0);
      gl.uniform1i(gl.getUniformLocation(progHero, "uFrame"), walkFrame);
      gl.uniform1i(gl.getUniformLocation(progHero, "uMode"), mode);
      gl.uniform1f(gl.getUniformLocation(progHero, "uFacing"), state.heroDir);
      gl.uniform1f(gl.getUniformLocation(progHero, "uTime"), t);
      bindTex(progHero, "uCol", 0, texMap.hero_col); bindTex(progHero, "uNrm", 1, texMap.hero_nrm); bindTex(progHero, "uEmi", 2, texMap.hero_emi);
      gl.bindVertexArray(quadGeo.vao); gl.drawElements(gl.TRIANGLES, quadGeo.count, gl.UNSIGNED_INT, 0);
    }

    // 2) Transparent 3D Atmospheric Pass (depth test ON, depth write OFF — sorted back-to-front!):
    //    MistFar (-3.7) -> TownRefl (-2.16) -> MistRiver (-1.1) -> BridgeRefl (-0.06) -> LanternCones (+0.06)
    if (withAtmo && mode === 2 && state.explode > 0.35) {
      gl.depthMask(false); gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      const drawMist = (z, sp, yt, yb, op, col, wb, sd, ov) => {
        const zv = z * state.explode, sz = planeSizeAtZ(zv);
        gl.useProgram(progMist);
        gl.uniformMatrix4fv(gl.getUniformLocation(progMist, "uVP"), false, vpMat);
        gl.uniform3f(gl.getUniformLocation(progMist, "uTranslate"), 0, 0, zv);
        gl.uniform2f(gl.getUniformLocation(progMist, "uScale"), sz[0]*ov, sz[1]*ov);
        gl.uniform1f(gl.getUniformLocation(progMist, "uSwayAmp"), 0.0);
        gl.uniform1f(gl.getUniformLocation(progMist, "uTime"), t);
        gl.uniform1f(gl.getUniformLocation(progMist, "uSpeed"), sp);
        gl.uniform1f(gl.getUniformLocation(progMist, "uYTop"), yt);
        gl.uniform1f(gl.getUniformLocation(progMist, "uYBot"), yb);
        gl.uniform1f(gl.getUniformLocation(progMist, "uOpacity"), op);
        gl.uniform1f(gl.getUniformLocation(progMist, "uWarmBoost"), wb);
        gl.uniform1f(gl.getUniformLocation(progMist, "uSeed"), sd);
        gl.uniform3fv(gl.getUniformLocation(progMist, "uMistCol"), col);
        bindTex(progMist, "uNoise", 0, texMap.noise_256);
        gl.bindVertexArray(quadGeo.vao); gl.drawElements(gl.TRIANGLES, quadGeo.count, gl.UNSIGNED_INT, 0);
      };
      const drawRefl = (z, kind, srcCol, srcEmi) => {
        const zv = z * state.explode, sz = planeSizeAtZ(zv);
        gl.useProgram(progRefl);
        gl.uniformMatrix4fv(gl.getUniformLocation(progRefl, "uVP"), false, vpMat);
        gl.uniform3f(gl.getUniformLocation(progRefl, "uTranslate"), 0, 0, zv);
        gl.uniform2f(gl.getUniformLocation(progRefl, "uScale"), sz[0], sz[1]);
        gl.uniform1f(gl.getUniformLocation(progRefl, "uSwayAmp"), 0.0);
        gl.uniform1i(gl.getUniformLocation(progRefl, "uKind"), kind);
        gl.uniform1f(gl.getUniformLocation(progRefl, "uTime"), t);
        gl.uniform1f(gl.getUniformLocation(progRefl, "uHeroU"), Math.max(0, Math.min(1, state.heroX/12.24+0.5)));
        gl.uniform1f(gl.getUniformLocation(progRefl, "uHeroDir"), state.heroDir);
        gl.uniform1i(gl.getUniformLocation(progRefl, "uHeroFrame"), walkFrame);
        gl.uniform1f(gl.getUniformLocation(progRefl, "uHeroVis"), heroVis);
        bindTex(progRefl, "uSrcCol", 0, srcCol); bindTex(progRefl, "uSrcEmi", 1, srcEmi);
        bindTex(progRefl, "uHeroCol", 2, texMap.hero_col); bindTex(progRefl, "uNoise", 3, texMap.noise_256);
        gl.bindVertexArray(quadGeo.vao); gl.drawElements(gl.TRIANGLES, quadGeo.count, gl.UNSIGNED_INT, 0);
      };

      drawMist(-3.7, 0.030, 0.25, 0.56, 0.44, [0.42, 0.58, 0.86], 0.0, 0.13, 1.06);
      drawRefl(-2.16, 0, texMap.L1_col, texMap.L1_emi);
      drawMist(-1.1, -0.020, 0.47, 0.65, 0.28, [0.36, 0.50, 0.78], 0.46, 0.57, 1.04);
      drawRefl(-0.06, 1, texMap.L2_col, texMap.L2_emi);

      // Additive Airborne Street Lantern Cones + Brazier Fire Glow (+0.06)
      gl.blendFunc(gl.ONE, gl.ONE);
      const zc = 0.06 * state.explode, szc = planeSizeAtZ(zc);
      gl.useProgram(progCones);
      gl.uniformMatrix4fv(gl.getUniformLocation(progCones, "uVP"), false, vpMat);
      gl.uniform3f(gl.getUniformLocation(progCones, "uTranslate"), 0, 0, zc);
      gl.uniform2f(gl.getUniformLocation(progCones, "uScale"), szc[0], szc[1]);
      gl.uniform1f(gl.getUniformLocation(progCones, "uSwayAmp"), 0.0);
      gl.uniform1f(gl.getUniformLocation(progCones, "uTime"), t);
      gl.bindVertexArray(quadGeo.vao); gl.drawElements(gl.TRIANGLES, quadGeo.count, gl.UNSIGNED_INT, 0);

      gl.depthMask(true); gl.disable(gl.BLEND);
    }
    gl.bindVertexArray(null);
  }

  let lastTs = performance.now(), tSec = 0;
  function tick(now) {
    const dt = Math.min(0.05, (now - lastTs) / 1000.0); lastTs = now; tSec += dt;
    if (state.demoExplodeT >= 0) {
      state.demoExplodeT += dt; const u = state.demoExplodeT / 4.2;
      if (u < 0.15) { state.explode = 0; state.yawDeg = 0; state.pitchDeg = 0; }
      else if (u < 0.65) { const p=(u-0.15)/0.50, s=p*p*(3-2*p); state.explode=s; state.yawDeg=Math.sin(s*Math.PI*0.72)*23.0; state.pitchDeg=-8.0*s; }
      else if (u < 1.0) { const p=(u-0.65)/0.35, s=p*p*(3-2*p); state.explode=1.0; state.yawDeg=18*(1-s); state.pitchDeg=-8*(1-s)-3.5*s; }
      else { state.demoExplodeT=-1; state.showFrames=false; document.getElementById("btnFrames").textContent="Layer Frames: OFF"; document.getElementById("btnFrames").classList.remove("active"); }
      syncUI();
    }
    let move = 0;
    if (state.keys.KeyD || state.keys.ArrowRight) move = 1;
    else if (state.keys.KeyA || state.keys.ArrowLeft) move = -1;
    else if (state.autoWalk) { if (state.heroX > 4.55) state.heroDir = -1; else if (state.heroX < -3.05) state.heroDir = 1; move = state.heroDir; }
    if (Math.abs(move) > 0.01) { state.heroDir = Math.sign(move); state.heroX = Math.max(-3.4, Math.min(4.95, state.heroX + move * 1.45 * dt)); }

    const walkFrame = Math.abs(move) > 0.01 ? (Math.floor(tSec * 8.0) % 4) : 1;
    const bob = Math.abs(move) > 0.01 ? Math.sin(tSec * 16.0) * 0.020 : 0;
    const heroZ = 0.28 * state.explode;
    const heroPos = [state.heroX, -0.425 + bob, heroZ];
    const heroFeet = [state.heroX, -1.075, heroZ];
    const heroLight = state.aimLight ? [state.cursorWorldX, state.cursorWorldY, heroZ + 0.55] : [state.heroX + 0.36 * state.heroDir, -0.52 + bob, heroZ + 0.26];

    const yawRad = (state.yawDeg + (state.draggingCam || state.demoExplodeT >= 0 ? 0 : Math.sin(tSec * 0.55) * 4.5)) * Math.PI / 180;
    const pitchRad = state.pitchDeg * Math.PI / 180;
    const dist = (state.demoExplodeT >= 0) ? 10.6 : 9.15;
    const look = [state.heroX * 0.12, -0.14, 0.0];
    const camPos = [look[0]+Math.sin(yawRad)*dist, look[1]-Math.sin(pitchRad)*dist*0.72, look[2]+Math.cos(yawRad)*Math.cos(pitchRad)*dist];
    const vpMat = mat4Mul(mat4Perspective(FOV_DEG*Math.PI/180, 16/9, 0.2, 80.0), mat4LookAt(camPos, look, [0,1,0]));
    const frameAlpha = state.showFrames ? 0.82 : 0.0;

    renderStage(fboMain, vpMat, camPos, 2, false, true, tSec, heroPos, heroFeet, heroLight, walkFrame, frameAlpha);
    const meta = CMP_META[state.cmp];
    if (state.cmp !== "off") renderStage(fboAlt, vpMat, camPos, meta.modeAlt===10?2:meta.modeAlt, meta.modeAlt===10, false, tSec, heroPos, heroFeet, heroLight, walkFrame, 0.0);

    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.disable(gl.DEPTH_TEST);
    gl.useProgram(progPost);
    bindTex(progPost, "uMain", 0, fboMain.tex); bindTex(progPost, "uAlt", 1, state.cmp !== "off" ? fboAlt.tex : fboMain.tex);
    gl.uniform1f(gl.getUniformLocation(progPost, "uTime"), tSec);
    gl.uniform1f(gl.getUniformLocation(progPost, "uDof"), state.dof ? 0.58 : 0.0);
    gl.uniform1f(gl.getUniformLocation(progPost, "uBloom"), 0.50);
    gl.uniform1f(gl.getUniformLocation(progPost, "uSplitX"), state.cmp === "off" ? -1.0 : state.splitX);
    const huv = projectPoint(vpMat, heroLight);
    gl.uniform2f(gl.getUniformLocation(progPost, "uHeroUv"), huv[0], huv[1]);
    gl.uniform3fv(gl.getUniformLocation(progPost, "uLaserCol"), meta.col);
    gl.bindVertexArray(fsVao); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.bindVertexArray(null);
    requestAnimationFrame(tick);
  }
  loadAllTextures(() => { syncUI(); requestAnimationFrame(tick); });
})();
</script>
</body>
</html>
"""


def main() -> None:
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    b64 = load_b64_map()
    html = HTML_TEMPLATE.replace("__ASSETS_JSON__", json.dumps(b64))
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Built V4 WebGL2 HD-2D lab -> {OUT_HTML} ({OUT_HTML.stat().st_size / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()
