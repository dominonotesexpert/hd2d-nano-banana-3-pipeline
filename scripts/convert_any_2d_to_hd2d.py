#!/usr/bin/env python3
"""Universal 1-Command Converter: ANY 2D Concept Image -> Playable Godot 4 & WebGL2 HD-2D Scene!

Zero hardcoded paths, zero scene-specific coordinates!
Works with:
  - Full Nano Banana 3 outputs (--image + --depth + --normal + optional --l0-plate / --l1-plate / --hero-sheet)
  - Minimal single-image mode (--image only -> automatic perspective/luminance depth + Sobel 3D normals)

Outputs:
  1. Baked 640x360 binary-alpha layers L0..L4 + pixel-locked unit 3D normals + emissive masks
  2. Bilateral-smoothed ink-free depth map + raw depth + smooth normals (for Pitfall #1/#2 live comparisons)
  3. Seamless periodic 256x256 3-channel FBM noise tile
  4. Auto-detected scene_config.json (dynamic warm light positions, sky god-ray origin, walkable ground Y, mood)
  5. Standalone zero-CDN offline WebGL2 playable browser lab (<out>/preview_webgl2.html)
  6. Optional --install-godot flag to drop straight into godot_project/assets/ (with safe backup & --restore-demo)
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import shutil
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent.parent
W, H = 640, 360


# =============================================================================
# DETERMINISTIC PIXEL-ART & GEOMETRY HELPERS
# =============================================================================

def load_rgb(path: Path, size: Tuple[int, int] = (W, H), resample=Image.Resampling.LANCZOS) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != size:
        im = im.resize(size, resample)
    return np.asarray(im, dtype=np.float32)


def load_l(path: Path, size: Tuple[int, int] = (W, H), resample=Image.Resampling.LANCZOS) -> np.ndarray:
    im = Image.open(path).convert("L")
    if im.size != size:
        im = im.resize(size, resample)
    return np.asarray(im, dtype=np.float32)


def dilate_mask(mask: np.ndarray, radius: int = 1) -> np.ndarray:
    im = Image.fromarray((mask.astype(np.uint8)) * 255, "L")
    for _ in range(radius):
        im = im.filter(ImageFilter.MaxFilter(3))
    return np.asarray(im) > 127


def erode_mask(mask: np.ndarray, radius: int = 1) -> np.ndarray:
    im = Image.fromarray((mask.astype(np.uint8)) * 255, "L")
    for _ in range(radius):
        im = im.filter(ImageFilter.MinFilter(3))
    return np.asarray(im) > 127


def close_mask(mask: np.ndarray, radius: int = 1) -> np.ndarray:
    return erode_mask(dilate_mask(mask, radius), radius)


def remove_small_components(mask: np.ndarray, min_area: int = 18) -> np.ndarray:
    h, w = mask.shape
    vis = np.zeros((h, w), dtype=bool)
    out = np.zeros((h, w), dtype=bool)
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not vis[y, x]:
                q = deque([(x, y)])
                vis[y, x] = True
                comp = [(x, y)]
                while q:
                    cx, cy = q.popleft()
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if 0 <= nx < w and 0 <= ny < h and mask[ny, nx] and not vis[ny, nx]:
                            vis[ny, nx] = True
                            q.append((nx, ny))
                            comp.append((nx, ny))
                if len(comp) >= min_area:
                    for cx, cy in comp:
                        out[cy, cx] = True
    return out


def fill_small_holes(mask: np.ndarray, max_hole_area: int = 260) -> np.ndarray:
    h, w = mask.shape
    inv = ~mask
    vis = np.zeros((h, w), dtype=bool)
    out = mask.copy()
    for y in range(h):
        for x in range(w):
            if inv[y, x] and not vis[y, x]:
                q = deque([(x, y)])
                vis[y, x] = True
                comp = [(x, y)]
                touches = (x == 0 or y == 0 or x == w - 1 or y == h - 1)
                while q:
                    cx, cy = q.popleft()
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if 0 <= nx < w and 0 <= ny < h and inv[ny, nx] and not vis[ny, nx]:
                            vis[ny, nx] = True
                            if nx == 0 or ny == 0 or nx == w - 1 or ny == h - 1:
                                touches = True
                            q.append((nx, ny))
                            comp.append((nx, ny))
                if not touches and len(comp) <= max_hole_area:
                    for cx, cy in comp:
                        out[cy, cx] = True
    return out


def bilateral_smooth_depth(d: np.ndarray, radius: int = 4, sigma_s: float = 3.0, sigma_r: float = 22.0) -> np.ndarray:
    """Strip thin dark brick/ink grooves while keeping true object silhouettes razor-sharp."""
    h, w = d.shape
    d_im = Image.fromarray(np.clip(d, 0, 255).astype(np.uint8), "L")
    d_closed = np.asarray(d_im.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3)), dtype=np.float32)
    d_clean = np.where(d > 15.0, np.maximum(d, d_closed * 0.85 + d * 0.15), d)

    dp = np.pad(d_clean, radius, mode="edge")
    acc = np.zeros_like(d_clean, dtype=np.float32)
    wsum = np.zeros_like(d_clean, dtype=np.float32)
    inv_2s2 = 1.0 / (2.0 * sigma_s * sigma_s)
    inv_2r2 = 1.0 / (2.0 * sigma_r * sigma_r)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            ws = math.exp(-(dx * dx + dy * dy) * inv_2s2)
            nbr = dp[radius + dy : radius + dy + h, radius + dx : radius + dx + w]
            diff = nbr - d_clean
            wt = ws * np.exp(-(diff * diff) * inv_2r2)
            acc += nbr * wt
            wsum += wt
    return np.clip(acc / np.maximum(wsum, 1e-6), 0.0, 255.0)


def normalize_normal_map(n_rgb: np.ndarray) -> np.ndarray:
    v = (n_rgb / 255.0) * 2.0 - 1.0
    v[..., 2] = np.clip(v[..., 2], 0.18, 1.0)
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    return np.clip((v * 0.5 + 0.5) * 255.0, 0.0, 255.0).astype(np.uint8)


def detect_sky_and_horizon(rgb: np.ndarray) -> np.ndarray:
    """Detect smooth sky & distant clouds connected to top border without cutting into detailed roofs/trees."""
    h, w, _ = rgb.shape
    lum = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    # Local 3x3 gradient magnitude detects crisp pixel-art outlines & roof shingles vs smooth sky/clouds!
    gx = np.abs(np.diff(lum, axis=1, prepend=lum[:, :1]))
    gy = np.abs(np.diff(lum, axis=0, prepend=lum[:1, :]))
    grad = gx + gy
    grad_blur = np.asarray(
        Image.fromarray(np.clip(grad * 800.0, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.4)),
        dtype=np.float32,
    ) / 255.0

    yy = np.arange(h)[:, None]
    # Sky pixels live in upper 52% of frame, have low local edge texture, and aren't very dark foliage silhouettes
    sky_cand = (yy < int(h * 0.52)) & (grad_blur < 0.16) & (lum > 0.24)
    # Border-seeded flood-fill from y=0..2 so enclosed bright windows/walls inside buildings are NEVER classified as sky!
    sky = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        for y in (0, 1, 2):
            if sky_cand[y, x] and not sky[y, x]:
                sky[y, x] = True
                q.append((x, y))
    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h and sky_cand[ny, nx] and not sky[ny, nx]:
                sky[ny, nx] = True
                q.append((nx, ny))
    sky = fill_small_holes(close_mask(sky, 1), max_hole_area=180)
    # Trim 1px bright sky anti-alias halo along top ridge/treeline silhouettes so ZERO bright fringe peeks on 3D orbit
    sky |= dilate_mask(sky, 1) & (lum > 0.48)
    return sky


def detect_corner_framing(rgb: np.ndarray, sky_mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Detect organic border-anchored foreground corner silhouettes (elliptical falloff, ZERO square box cuts!)."""
    h, w, _ = rgb.shape
    lum = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    # 1) Extreme top-corner overhanging foliage ONLY where dark silhouettes directly border the sky (L4)
    sky_near = dilate_mask(sky_mask, 14)
    d_tl = np.hypot(xx / (w * 0.24), yy / (h * 0.34))
    d_tr = np.hypot((w - 1.0 - xx) / (w * 0.24), yy / (h * 0.34))
    top_ell = (d_tl < 1.0) | (d_tr < 1.0)
    dark_canopy = top_ell & sky_near & (~sky_mask) & (lum < 0.22)
    l4 = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        if dark_canopy[0, x] and not l4[0, x]:
            l4[0, x] = True
            q.append((x, 0))
    for y in range(int(h * 0.28)):
        for x in (0, w - 1):
            if dark_canopy[y, x] and not l4[y, x]:
                l4[y, x] = True
                q.append((x, y))
    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h and dark_canopy[ny, nx] and not l4[ny, nx]:
                l4[ny, nx] = True
                q.append((nx, ny))
    l4 = fill_small_holes(remove_small_components(close_mask(l4, 1), min_area=40), max_hole_area=180)

    # 2) Bottom-corner framing foliage/rocks (L3) using smooth elliptical corner masks (NEVER grabs rectangular water boxes!)
    d_bl = np.hypot(xx / (w * 0.23), (h - 1.0 - yy) / (h * 0.26))
    d_br = np.hypot((w - 1.0 - xx) / (w * 0.23), (h - 1.0 - yy) / (h * 0.26))
    bot_ell = (d_bl < 1.0) | (d_br < 1.0)
    sat = (rgb.max(axis=-1) - rgb.min(axis=-1)) / np.maximum(rgb.max(axis=-1), 1.0)
    # Exclude smooth horizontal water (blue-teal low vertical texture)
    is_dark_fg = (lum < 0.24) | ((lum < 0.38) & (sat > 0.42))
    fg_cand = bot_ell & is_dark_fg
    l3 = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        if fg_cand[h - 1, x] and not l3[h - 1, x]:
            l3[h - 1, x] = True
            q.append((x, h - 1))
    for y in range(int(h * 0.76), h):
        for x in (0, w - 1):
            if fg_cand[y, x] and not l3[y, x]:
                l3[y, x] = True
                q.append((x, y))
    while q:
        cx, cy = q.popleft()
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h and fg_cand[ny, nx] and not l3[ny, nx]:
                l3[ny, nx] = True
                q.append((nx, ny))
    l3 = fill_small_holes(remove_small_components(close_mask(l3, 1), min_area=56), max_hole_area=260) & (~l4)
    return l3, l4


def fill_sky_backdrop(master: np.ndarray, sky_mask: np.ndarray) -> np.ndarray:
    """Create a 100% ghost-free atmospheric sky backdrop on L0 for single-image mode (no blurry building echoes!)."""
    out = inpaint_occluded_pixels(master, dilate_mask(~sky_mask, 2), iters=24)
    # Below the lowest sky scanline, smoothly extend the horizon twilight color downward (zero blurred building ghosts!)
    sky_rows = np.where(sky_mask.any(axis=1))[0]
    if len(sky_rows) > 0:
        last_y = int(sky_rows[-1])
        # Compute clean median horizon strip from bottom 6 rows of sky
        h0 = max(0, last_y - 6)
        horizon_col = np.median(out[h0 : last_y + 1].reshape(-1, 3), axis=0).astype(np.float32)
        for y in range(last_y + 1, out.shape[0]):
            t = min(1.0, (y - last_y) / max(1.0, out.shape[0] - last_y))
            out[y] = horizon_col * (1.0 - 0.35 * t)
        # Blend 12px transition band smoothly
        b0 = max(0, last_y - 10)
        for y in range(b0, last_y + 1):
            w_h = (y - b0) / max(1.0, last_y - b0)
            row_hole = ~sky_mask[y]
            out[y, row_hole] = out[y, row_hole] * (1.0 - 0.55 * w_h) + horizon_col * (0.55 * w_h)
    return np.clip(out, 0.0, 255.0)


def estimate_coherent_fallback_depth(rgb: np.ndarray, sky_mask: np.ndarray, l3_mask: np.ndarray, l4_mask: np.ndarray) -> np.ndarray:
    """Object-coherent fallback depth map for single-image mode (NEVER slices vertical buildings horizontally!)."""
    h, w, _ = rgb.shape
    depth = np.full((h, w), 145.0, dtype=np.float32)  # Unified midground stage (keeps entire buildings/roofs intact!)
    depth[sky_mask] = 8.0                             # Far sky / clouds
    depth[l3_mask] = 215.0                            # Near bottom-corner framing bushes/props
    depth[l4_mask] = 248.0                            # Extreme top-corner overhanging branches
    d_im = Image.fromarray(np.clip(depth, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.5))
    return np.asarray(d_im, dtype=np.float32)


def find_depth_valley_thresholds(smooth_dep: np.ndarray) -> Tuple[float, float, float, float]:
    """Find natural histogram valleys in a real NB3 depth map so layer cuts NEVER bisect a building's depth peak!"""
    vals = smooth_dep[smooth_dep > 16.0]
    if len(vals) < 2000:
        return 45.0, 115.0, 185.0, 222.0
    hist, _ = np.histogram(vals, bins=256, range=(0, 256))
    # Smooth 1D histogram with Gaussian kernel to find stable valleys between depth planes
    k = np.exp(-0.5 * (np.arange(-6, 7) / 2.5) ** 2)
    k /= k.sum()
    hs = np.convolve(hist.astype(np.float32), k, mode="same")
    qs = np.percentile(vals, [28, 56, 82, 93])
    snapped = []
    for q in qs:
        lo = max(18, int(q) - 18)
        hi = min(250, int(q) + 18)
        best = lo + int(np.argmin(hs[lo : hi + 1]))
        snapped.append(float(best))
    # Ensure strictly monotonic separation
    for i in range(1, len(snapped)):
        if snapped[i] <= snapped[i - 1] + 6.0:
            snapped[i] = min(252.0, snapped[i - 1] + 8.0)
    return snapped[0], snapped[1], snapped[2], snapped[3]


def estimate_normals_from_rgb_depth(rgb: np.ndarray, depth: np.ndarray) -> np.ndarray:
    """Gentle relief 3D normals from luminance micro-texture (ZERO depth-step cliff craters on roofs/walls!)."""
    lum = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]) / 255.0
    d_n = depth / 255.0
    # Smooth slightly before Sobel so pixel noise never becomes harsh dark shadow speckles
    lum_s = np.asarray(
        Image.fromarray(np.clip(lum * 255.0, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(0.8)),
        dtype=np.float32,
    ) / 255.0
    gx_l = np.zeros_like(lum_s)
    gy_l = np.zeros_like(lum_s)
    gx_l[:, 1:-1] = np.clip((lum_s[:, 2:] - lum_s[:, :-2]) * 1.4, -0.55, 0.55)
    gy_l[1:-1, :] = np.clip(-(lum_s[2:, :] - lum_s[:-2, :]) * 1.4, -0.55, 0.55)

    nx = -gx_l
    ny = -gy_l
    nz = np.ones_like(nx) * 1.0
    # Keep sky strictly flat camera-facing (#8080FF)
    sky = d_n < 0.07
    nx[sky] = 0.0
    ny[sky] = 0.0
    nz[sky] = 1.0
    v = np.stack([nx, ny, nz], axis=-1)
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    return np.clip((v * 0.5 + 0.5) * 255.0, 0.0, 255.0).astype(np.uint8)


def inpaint_occluded_pixels(rgb: np.ndarray, hole_mask: np.ndarray, iters: int = 28) -> np.ndarray:
    """Fast deterministic neighbor-diffusion inpainting to heal behind occluded foreground cards."""
    out = rgb.astype(np.float32).copy()
    valid = (~hole_mask).copy()
    if not hole_mask.any() or not valid.any():
        return out
    # First: nearest horizontal scanline fill for large interior gaps (preserves sky/horizon bands cleanly!)
    h, w, _ = out.shape
    for y in range(h):
        row_v = valid[y]
        if row_v.any() and (~row_v).any():
            xs = np.where(row_v)[0]
            missing = np.where(~row_v)[0]
            # Interpolate between left and right valid neighbors on same scanline
            idx_r = np.searchsorted(xs, missing)
            idx_l = np.clip(idx_r - 1, 0, len(xs) - 1)
            idx_r = np.clip(idx_r, 0, len(xs) - 1)
            xl, xr = xs[idx_l], xs[idx_r]
            span = np.maximum(xr - xl, 1).astype(np.float32)
            t = np.clip((missing - xl) / span, 0.0, 1.0)[:, None]
            out[y, missing] = out[y, xl] * (1.0 - t) + out[y, xr] * t
    # Second: iterative 4-neighbor harmonic smoothing inside hole_mask only so fills blend seamlessly
    for _ in range(iters):
        p = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge")
        avg = 0.25 * (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:])
        out[hole_mask] = avg[hole_mask]
    return np.clip(out, 0.0, 255.0)


def build_shared_palette(images_rgb: List[np.ndarray], n_colors: int = 88) -> np.ndarray:
    strip = np.concatenate([np.clip(im, 0, 255).astype(np.uint8) for im in images_rgb], axis=0)
    q = Image.fromarray(strip, "RGB").quantize(colors=n_colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[: n_colors * 3], dtype=np.float32).reshape(-1, 3)
    anchors = np.array(
        [
            [14, 18, 34],
            [24, 34, 62],
            [255, 246, 200],
            [255, 206, 102],
            [255, 146, 48],
            [228, 128, 52],
            [68, 138, 128],
            [114, 198, 214],
        ],
        dtype=np.float32,
    )
    return np.vstack([pal, anchors])


def quantize_nodither(rgb: np.ndarray, pal: np.ndarray) -> np.ndarray:
    h, w, _ = rgb.shape
    flat = rgb.reshape(-1, 3).astype(np.float32)
    w_rgb = np.array([2.0, 4.0, 3.0], dtype=np.float32)
    out = np.empty_like(flat, dtype=np.uint8)
    for i in range(0, flat.shape[0], 16384):
        pts = flat[i : i + 16384]
        diff = pts[:, None, :] - pal[None, :, :]
        idx = np.argmin(np.sum(diff * diff * w_rgb[None, None, :], axis=-1), axis=-1)
        out[i : i + 16384] = np.clip(pal[idx], 0, 255).astype(np.uint8)
    return out.reshape(h, w, 3)


def decontaminate_edge(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    out = rgb.copy()
    eroded = erode_mask(mask, 1)
    border = mask & (~eroded)
    pad = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
    pm = np.pad(eroded, ((1, 1), (1, 1)), mode="constant", constant_values=False)
    for y, x in zip(*np.where(border)):
        acc = np.zeros(3, dtype=np.float32)
        cnt = 0
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if pm[y + 1 + dy, x + 1 + dx]:
                    acc += pad[y + 1 + dy, x + 1 + dx]
                    cnt += 1
        if cnt > 0:
            avg = acc / cnt
            if rgb[y, x].mean() > avg.mean() + 18.0:
                out[y, x] = np.clip(avg * 0.88, 0, 255).astype(np.uint8)
    return out


def detect_emissive(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    warm = (r > 175) & (g > 110) & ((r - b) > 52)
    core = (r > 225) & (g > 180) & (b > 90) & ((r - b) > 25)
    ys = np.arange(rgb.shape[0])[:, None]
    celestial = (ys < 105) & (r > 195) & (g > 190) & (b > 155)
    em = np.zeros(rgb.shape[:2], dtype=np.float32)
    em[warm] = np.clip((r[warm] - 165.0) / 80.0, 0.35, 0.95)
    em[core] = 1.0
    em[celestial] = np.clip((r[celestial] - 185.0) / 70.0, 0.45, 1.0)
    em[~mask] = 0.0
    return np.clip(em * 255.0, 0, 255).astype(np.uint8)


def generate_seamless_noise_256(seed: int = 2026) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = 256
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n

    def periodic_fbm(base_freq: int, octaves: int = 4) -> np.ndarray:
        acc = np.zeros((n, n), dtype=np.float32)
        amp = 1.0
        amp_sum = 0.0
        for o in range(octaves):
            f = base_freq * (2 ** o)
            grid = rng.uniform(0.0, 1.0, (f, f)).astype(np.float32)
            gx = xx * f
            gy = yy * f
            ix = np.floor(gx).astype(np.int32) % f
            iy = np.floor(gy).astype(np.int32) % f
            fx = gx - np.floor(gx)
            fy = gy - np.floor(gy)
            ux = fx * fx * (3.0 - 2.0 * fx)
            uy = fy * fy * (3.0 - 2.0 * fy)
            c00 = grid[iy, ix]
            c10 = grid[iy, (ix + 1) % f]
            c01 = grid[(iy + 1) % f, ix]
            c11 = grid[(iy + 1) % f, (ix + 1) % f]
            val = (c00 * (1 - ux) + c10 * ux) * (1 - uy) + (c01 * (1 - ux) + c11 * ux) * uy
            acc += val * amp
            amp_sum += amp
            amp *= 0.5
        acc /= amp_sum
        return np.clip((acc - acc.min()) / max(acc.max() - acc.min(), 1e-5) * 255.0, 0, 255).astype(np.uint8)

    return np.dstack([periodic_fbm(6, 4), periodic_fbm(10, 4), periodic_fbm(16, 3)])


def extract_hero_from_sheet(sheet_path: Path, out_dir: Path) -> None:
    """Extract 4-frame hero walk cycle on solid #FF00FF magenta into 256x64 RGBA + normals + emissive."""
    raw = Image.open(sheet_path).convert("RGBA")
    arr = np.asarray(raw, dtype=np.float32)
    rh, rw = arr.shape[:2]
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    is_mag = (r > 155) & (b > 155) & (g < 115) & ((r - g) > 55) & ((b - g) > 55)
    bg = np.zeros((rh, rw), dtype=bool)
    q = deque()
    for x in range(rw):
        for y in (0, rh - 1):
            if is_mag[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((x, y))
    for y in range(rh):
        for x in (0, rw - 1):
            if is_mag[y, x] and not bg[y, x]:
                bg[y, x] = True
                q.append((x, y))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < rw and 0 <= ny < rh and is_mag[ny, nx] and not bg[ny, nx]:
                bg[ny, nx] = True
                q.append((nx, ny))
    fg = (~bg) & (~((r > 195) & (b > 195) & (g < 75)))
    col_any = fg.any(axis=0)
    spans = []
    in_s, s0 = False, 0
    for x in range(rw):
        if col_any[x] and not in_s:
            in_s, s0 = True, x
        elif not col_any[x] and in_s:
            in_s = False
            if x - s0 > 30:
                spans.append((s0, x))
    if in_s and rw - s0 > 30:
        spans.append((s0, rw))
    if len(spans) != 4:
        # Fallback: equal 4 vertical slices
        step = rw // 4
        spans = [(i * step, (i + 1) * step) for i in range(4)]

    rgb_clean = arr[..., :3].copy()
    fringe = fg & (r > 120) & (b > 120) & (g < 95) & ((r - g) > 45) & ((b - g) > 45)
    rgb_clean[fringe] = np.array([22.0, 26.0, 48.0], dtype=np.float32)

    CELL, TARGET_H = 64, 52
    sheet_col = Image.new("RGBA", (CELL * 4, CELL), (0, 0, 0, 0))
    sheet_nrm = Image.new("RGBA", (CELL * 4, CELL), (128, 128, 255, 0))
    sheet_emi = Image.new("RGBA", (CELL * 4, CELL), (0, 0, 0, 0))
    boxes = []
    for x0, x1 in spans:
        ys = np.where(fg[:, x0:x1].any(axis=1))[0]
        y0, y1 = (int(ys[0]), int(ys[-1]) + 1) if len(ys) else (0, rh)
        boxes.append((x0, y0, x1, y1))
    med_h = max(float(np.median([b_[3] - b_[1] for b_ in boxes])), 1.0)
    scale = TARGET_H / med_h

    for i, (x0, y0, x1, y1) in enumerate(boxes):
        rgba = np.dstack([np.clip(rgb_clean[y0:y1, x0:x1], 0, 255).astype(np.uint8), fg[y0:y1, x0:x1].astype(np.uint8) * 255])
        nw = max(1, int(round((x1 - x0) * scale)))
        nh = max(1, int(round((y1 - y0) * scale)))
        ra = np.asarray(Image.fromarray(rgba, "RGBA").resize((nw, nh), Image.Resampling.BOX), dtype=np.float32)
        m = ra[..., 3] >= 120
        ra[..., 3] = np.where(m, 255, 0)
        ox, oy = (CELL - nw) // 2, (CELL - 2) - nh
        cell = np.zeros((CELL, CELL, 4), dtype=np.uint8)
        ys0, yd0 = max(0, -oy), max(0, oy)
        xs0, xd0 = max(0, -ox), max(0, ox)
        ch, cw = min(nh - ys0, CELL - yd0), min(nw - xs0, CELL - xd0)
        cell[yd0 : yd0 + ch, xd0 : xd0 + cw] = np.clip(ra[ys0 : ys0 + ch, xs0 : xs0 + cw], 0, 255).astype(np.uint8)

        cmask = cell[..., 3] > 128
        ys_c, xs_c = np.where(cmask)
        cxb = float(np.median(xs_c)) if len(xs_c) else 32.0
        cyb = float(np.median(ys_c)) if len(ys_c) else 32.0
        yy, xx = np.mgrid[0:CELL, 0:CELL].astype(np.float32)
        nx = np.clip((xx - cxb) / 14.0, -0.75, 0.75)
        ny = np.clip(-(yy - cyb) / 22.0, -0.55, 0.75)
        nz = np.sqrt(np.clip(1.0 - nx * nx * 0.65 - ny * ny * 0.45, 0.25, 1.0))
        v = np.stack([nx, ny, nz], axis=-1)
        v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
        ncell = np.zeros((CELL, CELL, 4), dtype=np.uint8)
        ncell[..., :3] = np.clip((v * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
        ncell[..., 3] = cell[..., 3]
        ncell[~cmask, :3] = [128, 128, 255]

        cr, cg, cb = cell[..., 0].astype(np.float32), cell[..., 1].astype(np.float32), cell[..., 2].astype(np.float32)
        is_lan = cmask & (xx >= cxb + 8) & (cr > 200) & (cg > 150) & ((cr - cb) > 45)
        ecell = np.zeros((CELL, CELL, 4), dtype=np.uint8)
        ecell[is_lan] = [255, 224, 130, 255]

        sheet_col.paste(Image.fromarray(cell, "RGBA"), (i * CELL, 0))
        sheet_nrm.paste(Image.fromarray(ncell, "RGBA"), (i * CELL, 0))
        sheet_emi.paste(Image.fromarray(ecell, "RGBA"), (i * CELL, 0))

    sheet_col.save(out_dir / "hero_walk_sheet.png")
    sheet_nrm.save(out_dir / "hero_normal_sheet.png")
    sheet_emi.save(out_dir / "hero_emissive_sheet.png")


def uv_to_world_z0(u: float, v: float, z: float = 0.22) -> List[float]:
    """Convert 0..1 screen UV into frustum-matched world XYZ at plane z (FOV=38 deg, CAM_BASE_Z=10)."""
    h = 2.0 * (10.0 - z) * math.tan(math.radians(38.0 * 0.5))
    w = h * (16.0 / 9.0)
    wx = (u - 0.5) * w
    wy = (0.5 - v) * h
    return [round(wx, 3), round(wy, 3), round(z, 3)]


def auto_detect_scene_lights(master: np.ndarray, l2_mask: np.ndarray, l3_mask: np.ndarray, walk_y: float) -> Dict:
    """Detect localized warm glowing lamps/windows (ignoring sunlit roads/walls!) + sky sun/moon origin."""
    r, g, b = master[..., 0], master[..., 1], master[..., 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    # Local contrast check: real glowing lamps/windows are MUCH brighter than their 18px neighborhood (excludes bright roads/plaster!)
    lum_local_bg = np.asarray(
        Image.fromarray(np.clip(lum, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(14)),
        dtype=np.float32,
    )
    local_pop = np.clip((lum - lum_local_bg - 28.0) / 80.0, 0.0, 1.0)
    warm_core = np.clip((r - 200.0) / 55.0, 0.0, 1.0) * np.clip((r - b - 55.0) / 95.0, 0.0, 1.0) * local_pop

    yy, xx = np.mgrid[0:H, 0:W]
    cand = (warm_core > 0.22) & (yy >= int(H * 0.16)) & (yy <= int(H * 0.78)) & (l2_mask | l3_mask)

    score_blur = np.asarray(
        Image.fromarray(np.clip(warm_core * cand * 255.0, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(3)),
        dtype=np.float32,
    )
    found_uvs: List[Tuple[float, float, float]] = []
    work = score_blur.copy()
    for _ in range(3):
        idx = int(np.argmax(work))
        val = float(work.flat[idx])
        if val < 24.0:
            break
        py, px = divmod(idx, W)
        found_uvs.append((px / float(W), py / float(H), min(1.0, val / 160.0)))
        work[max(0, py - 54) : min(H, py + 54), max(0, px - 80) : min(W, px + 80)] = 0.0

    found_uvs.sort(key=lambda t: t[0])
    lantern_uvs = []
    lantern_world = []
    for i in range(3):
        if i < len(found_uvs):
            u, v, strength = found_uvs[i]
            lantern_uvs.append([round(u, 4), round(v, 4), round(min(0.85, 0.35 + strength * 0.45), 3)])
            lantern_world.append(uv_to_world_z0(u, v, 0.24))
        else:
            lantern_uvs.append([0.5, 0.5, 0.0])
            lantern_world.append([0.0, 20.0, 0.24])

    brazier_uv = [0.2, 0.75, 0.0]
    brazier_world = [0.0, 20.0, 0.95]

    # Auto-detect brightest sky point (sun / moon) in upper 34% for slanted volumetric god-rays!
    sky_lum = (0.299 * r + 0.587 * g + 0.114 * b)[: int(H * 0.34), :]
    sky_blur = np.asarray(
        Image.fromarray(np.clip(sky_lum, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(6)),
        dtype=np.float32,
    )
    sidx = int(np.argmax(sky_blur))
    sy, sx = divmod(sidx, W)
    sky_light_uv = [round(sx / float(W), 4), round(sy / float(H), 4)]
    sky_col = master[sy, sx] / 255.0
    # Warm golden sunbeam vs cool silver moonbeam auto-tint!
    is_warm_sky = (sky_col[0] - sky_col[2]) > 0.10
    godray_col = [0.96, 0.74, 0.44] if is_warm_sky else [0.48, 0.68, 0.96]
    # Auto-derive soft atmospheric haze color from upper horizon median
    haze_band = master[int(H * 0.18) : int(H * 0.38), :, :] / 255.0
    haze_med = np.median(haze_band.reshape(-1, 3), axis=0)
    haze_col = [round(float(np.clip(c * 0.48, 0.05, 0.42)), 3) for c in haze_med]
    # Estimate overall brightness so daytime/sunset scenes don't get crushed too dark
    scene_lum = float(np.mean(0.299 * r + 0.587 * g + 0.114 * b) / 255.0)
    ambient_boost = round(float(np.clip(0.95 + (scene_lum - 0.30) * 1.15, 0.85, 1.55)), 3)

    # Convert walkable ground uv.y to world Y at z = 0.28 (hero plane)
    plane_h = 2.0 * (10.0 - 0.28) * math.tan(math.radians(38.0 * 0.5))
    hero_feet_y = (0.5 - walk_y) * plane_h
    hero_y = hero_feet_y + 0.65

    return {
        "preset": "custom",
        "walk_y": round(walk_y, 4),
        "hero_y": round(hero_y, 3),
        "hero_feet_y": round(hero_feet_y, 3),
        "shadow_uv_min": round(max(0.0, walk_y - 0.045), 4),
        "shadow_uv_max": round(min(1.0, walk_y + 0.045), 4),
        "lantern_world": lantern_world,
        "lantern_uvs": lantern_uvs,
        "brazier_world": brazier_world,
        "brazier_uv": brazier_uv,
        "sky_light_uv": sky_light_uv,
        "godray_color": godray_col,
        "haze_color": haze_col,
        "ambient_boost": ambient_boost,
        "detected_lights_count": len(found_uvs),
    }


def build_generic_webgl2_preview(out_dir: Path, cfg: Dict, title: str) -> Path:
    """Bundle a standalone zero-CDN WebGL2 HTML5 playable viewer for the reader's OWN converted scene!"""
    import importlib.util

    builder_path = REPO_ROOT / "scripts" / "build_web_lab.py"
    spec = importlib.util.spec_from_file_location("build_web_lab", str(builder_path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    tpl: str = mod.HTML_TEMPLATE

    asset_keys = [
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
    b64_map = {}
    for k, fn in asset_keys:
        b64_map[k] = "data:image/png;base64," + base64.b64encode((out_dir / fn).read_bytes()).decode("ascii")

    html = tpl.replace("__ASSETS_JSON__", json.dumps(b64_map))
    html = html.replace("Twilight Lantern Bridge", title)
    # Patch custom scene_config parameters into the standalone WebGL2 viewer!
    water_y = float(cfg.get("water_y", 1.25))
    hy = float(cfg["hero_y"])
    hfy = float(cfg["hero_feet_y"])
    smin, smax = float(cfg["shadow_uv_min"]), float(cfg["shadow_uv_max"])
    amb_b = float(cfg["ambient_boost"])
    lw = cfg["lantern_world"]
    lu = cfg["lantern_uvs"]
    bw = cfg["brazier_world"]
    bu = cfg["brazier_uv"]
    sl = cfg["sky_light_uv"]
    gc = cfg["godray_color"]
    hc = cfg["haze_color"]

    # Inject clean artist-faithful custom-scene lighting overrides!
    # Preserves original painted twilight/sunset/daylight color harmony (ZERO dark-blue night blotches, ZERO white wall burnout!)
    html = html.replace(
        "float fjordBlend = (uLayerId < 0.5) ? smoothstep(0.492, 0.578, uv.y) : 0.0;",
        f"float fjordBlend = (uLayerId < 0.5 && {water_y:.3f} < 0.99) ? smoothstep({water_y - 0.03:.3f}, {water_y + 0.05:.3f}, uv.y) : 0.0;",
    )
    html = html.replace(
        """        vec3 amb = vec3(0.19, 0.25, 0.42);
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
        col = alb.rgb * (lsum / (1.0 + max(lsum - vec3(1.20), vec3(0.0)) * 0.68));""",
        f"""        // Artist-faithful custom scene relighting: preserves original painted sky/roof/wall harmony while
        // adding crisp directional rim & smooth dynamic lantern/window illumination (ZERO dark blotches or white blowout!)
        vec3 amb = vec3(0.74, 0.76, 0.84);
        if (uLayerId < 0.5) amb = vec3(0.96, 0.96, 0.98);
        else if (uLayerId > 2.5) amb = vec3(0.68, 0.70, 0.78);
        vec3 mdir = normalize(vec3({(sl[0] - 0.5) * 1.6:.3f}, 0.72, 0.58));
        float mndl = max(dot(N, mdir), 0.0);
        vec3 mTerm = vec3({gc[0]*0.26:.3f}, {gc[1]*0.26:.3f}, {gc[2]*0.26:.3f}) * mix(0.25, 1.0, quant3(mndl));
        vec3 hTerm = vec3(0.0);
        if (uHeroVis > 0.5) {{
          vec3 dh = uHeroLight - vWorldPos;
          float ah = clamp(1.0 - length(vec3(dh.x, dh.y, dh.z * 0.65)) / 2.65, 0.0, 1.0);
          float nlh = max(dot(N, normalize(vec3(dh.x, dh.y, max(dh.z, 0.40)))), 0.0);
          hTerm = vec3(1.05, 0.72, 0.32) * (ah * ah) * mix(0.45, 1.0, quant3(nlh)) * (uHeroPower * 0.42 * fh);
        }}
        vec3 lTerm = vec3(0.0);
        if (uLayerId >= 1.5) {{
          vec3 lp0 = vec3({lw[0][0]}, {lw[0][1]}, {lw[0][2]});
          vec3 lp1 = vec3({lw[1][0]}, {lw[1][1]}, {lw[1][2]});
          vec3 lp2 = vec3({lw[2][0]}, {lw[2][1]}, {lw[2][2]});
          float ls0 = {lu[0][2]:.3f}, ls1 = {lu[1][2]:.3f}, ls2 = {lu[2][2]:.3f};
          if (ls0 > 0.05) {{ float a = clamp(1.0 - length(lp0 - vWorldPos)/1.65, 0.0, 1.0); lTerm += vec3(1.05, 0.68, 0.28) * (a*a) * 0.36 * ls0 * fl0; }}
          if (ls1 > 0.05) {{ float a = clamp(1.0 - length(lp1 - vWorldPos)/1.65, 0.0, 1.0); lTerm += vec3(1.05, 0.68, 0.28) * (a*a) * 0.36 * ls1 * fl1; }}
          if (ls2 > 0.05) {{ float a = clamp(1.0 - length(lp2 - vWorldPos)/1.65, 0.0, 1.0); lTerm += vec3(1.05, 0.68, 0.28) * (a*a) * 0.36 * ls2 * fl2; }}
        }}
        vec3 rawCol = alb.rgb * (amb + mTerm + hTerm + lTerm);
        // Gentle filmic shoulder prevents already-lit walls, clouds & cobblestones from blowing out to flat white!
        col = rawCol / (1.0 + max(rawCol - vec3(0.84), vec3(0.0)) * 1.45);""",
    )
    html = html.replace(
        "uv.y > 0.620 && uv.y < 0.680",
        f"uv.y > {smin:.4f} && uv.y < {smax:.4f}",
    )
    html = html.replace(
        "const heroPos = [state.heroX, -0.425 + bob, heroZ];",
        f"const heroPos = [state.heroX, {hy:.3f} + bob, heroZ];",
    )
    html = html.replace(
        "const heroFeet = [state.heroX, -1.075, heroZ];",
        f"const heroFeet = [state.heroX, {hfy:.3f}, heroZ];",
    )
    html = html.replace(
        "vec2 rel = uv - vec2(0.650, 0.140);",
        f"vec2 rel = uv - vec2({sl[0]:.4f}, {sl[1]:.4f});",
    )
    html = html.replace(
        "col += vec3(0.48, 0.68, 0.96) * rr * 0.22;",
        f"col += vec3({gc[0]:.3f}, {gc[1]:.3f}, {gc[2]:.3f}) * rr * 0.14;",
    )
    html = html.replace(
        "vec3(0.08, 0.13, 0.25)",
        f"vec3({hc[0]:.3f}, {hc[1]:.3f}, {hc[2]:.3f})",
    )
    # Prevent bright sunset skies from clipping white under bloom; reduce sky bloom slightly
    html = html.replace(
        "float m = smoothstep(0.82, 0.99, max(dot(c, vec3(0.299,0.587,0.114)), max(c.r, max(c.g, c.b))*0.94));",
        "float m = smoothstep(0.88, 1.0, max(dot(c, vec3(0.299,0.587,0.114)), max(c.r, max(c.g, c.b))*0.92)) * smoothstep(0.16, 0.34, uv.y);",
    )
    # Disable Twilight-Bridge-specific canal reflection cards & river mist in custom non-water scenes
    if water_y >= 0.99:
        html = html.replace("drawRefl(-2.16, 0, texMap.L1_col, texMap.L1_emi);", "// custom scene: no bridge canal refl")
        html = html.replace("drawRefl(-0.06, 1, texMap.L2_col, texMap.L2_emi);", "// custom scene: no bridge arch refl")
        html = html.replace("drawMist(-1.1, -0.020, 0.47, 0.65, 0.28, [0.36, 0.50, 0.78], 0.46, 0.57, 1.04);", "// custom scene: keep foreground crystal clear")
    # Update airborne glows to localized gentle warm halos at auto-detected glowing windows/lamps (NO harsh downward bridge cones!)
    html = html.replace(
        "float lxs[3] = float[3](0.280, 0.498, 0.719);",
        f"vec3 lpts[3] = vec3[3](vec3({lu[0][0]},{lu[0][1]},{lu[0][2]}), vec3({lu[1][0]},{lu[1][1]},{lu[1][2]}), vec3({lu[2][0]},{lu[2][1]},{lu[2][2]}));",
    )
    html = html.replace(
        "vec2 dv = (uv - vec2(lxs[i], 0.470)) * vec2(16.0/9.0, 1.0);",
        "if (lpts[i].z < 0.05) continue; vec2 dv = (uv - lpts[i].xy) * vec2(16.0/9.0, 1.0);",
    )
    html = html.replace(
        "float cy = uv.y - 0.468; float cone = 0.0;",
        "float cy = -1.0; float cone = 0.0;",
    )
    html = html.replace(
        "float dx = abs(uv.x - lxs[i]) / (0.012 + cy * 0.30);",
        "float dx = 2.0;",
    )
    html = html.replace(
        "acc += vec3(1.0, 0.70, 0.26) * clamp(halo + cone, 0.0, 1.0) * 0.38 * fl;",
        "acc += vec3(1.0, 0.72, 0.30) * clamp(halo, 0.0, 1.0) * 0.22 * fl * lpts[i].z;",
    )
    html = html.replace(
        "vec2 db = (uv - vec2(0.194, 0.758)) * vec2(16.0/9.0, 1.0);",
        f"vec2 db = (uv - vec2({bu[0]:.4f}, {bu[1]:.4f})) * vec2(16.0/9.0, 1.0);",
    )
    html = html.replace(
        "acc += vec3(1.0, 0.50, 0.14) * clamp(br, 0.0, 1.0) * 0.36 * fb;",
        f"acc += vec3(1.0, 0.50, 0.14) * clamp(br, 0.0, 1.0) * {0.22 * bu[2]:.3f} * fb;",
    )
    # Remove hardcoded bridge-brazier rising sparks in custom scenes (keep only ambient golden fireflies!)
    html = html.replace("bool isB = (i < 7);", "bool isB = false;")
    # Subtle warm hero lantern aura (never washes out background!)
    html = html.replace(
        "float aura = exp(-dot(dv, dv) * 56.0) * 0.18 + exp(-dot(dv, dv) * 260.0) * 0.22;",
        "float aura = exp(-dot(dv, dv) * 85.0) * 0.11 + exp(-dot(dv, dv) * 320.0) * 0.14;",
    )

    out_html = out_dir / "preview_webgl2.html"
    out_html.write_text(html, encoding="utf-8")
    return out_html


def restore_default_demo() -> None:
    godot_assets = REPO_ROOT / "godot_project" / "assets"
    backup = REPO_ROOT / "godot_project" / "assets_twilight_bridge_backup"
    if not backup.is_dir():
        print("No backup found; godot_project/assets already contains the default Twilight Lantern Bridge demo.")
        return
    for p in backup.iterdir():
        if p.is_file():
            shutil.copy2(p, godot_assets / p.name)
    print(f"Restored default Twilight Lantern Bridge assets into {godot_assets}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert ANY 2D concept image into a playable Godot 4 & WebGL2 HD-2D scene!")
    ap.add_argument("--image", type=Path, help="Input 2D concept art PNG/JPG (required unless --restore-demo)")
    ap.add_argument("--depth", type=Path, default=None, help="Optional NB3 0px-aligned metric depth map (grayscale)")
    ap.add_argument("--normal", type=Path, default=None, help="Optional NB3 0px-aligned camera-space 3D normal map")
    ap.add_argument("--l0-plate", type=Path, default=None, help="Optional NB3 inpainted L0 far background plate")
    ap.add_argument("--l1-plate", type=Path, default=None, help="Optional NB3 inpainted L1 midground plate")
    ap.add_argument("--hero-sheet", type=Path, default=None, help="Optional 4-frame hero walk sheet on #FF00FF magenta")
    ap.add_argument("--walk-y", type=float, default=0.72, help="Walkable ground UV Y coordinate in [0.45..0.90] (default: 0.72)")
    ap.add_argument("--water-y", type=float, default=1.25, help="Optional L0 water horizon UV Y (e.g. 0.65); >=1.0 disables water (default: off)")
    ap.add_argument("--title", type=str, default=None, help="Custom scene display title")
    ap.add_argument("--out", type=Path, default=Path("output/custom_hd2d"), help="Output directory")
    ap.add_argument("--install-godot", action="store_true", help="Copy baked scene into godot_project/assets/ (backs up default demo first)")
    ap.add_argument("--restore-demo", action="store_true", help="Restore the default Twilight Lantern Bridge demo into godot_project/assets/")
    args = ap.parse_args()

    if args.restore_demo:
        restore_default_demo()
        return

    if args.image is None or not args.image.is_file():
        raise SystemExit("ERROR: Please pass --image path/to/your_2d_concept.png")

    out_dir: Path = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    title = args.title or args.image.stem.replace("_", " ").replace("-", " ").title()

    print(f"1) Loading concept image: {args.image} -> {W}x{H}")
    master = load_rgb(args.image, (W, H), Image.Resampling.LANCZOS)
    Image.fromarray(np.clip(master, 0, 255).astype(np.uint8), "RGB").save(out_dir / "master_640.png")

    # Depth & Layer Decomposition:
    #  - With real NB3 --depth: valley-aware 5-plane Z slicing (keeps buildings intact on their true depth peaks!)
    #  - Single-image-only fallback (no --depth): sky-flood L0 + unified intact midground L2 + border-anchored L3/L4
    #    framing silhouettes -> GUARANTEES ZERO roof/wall horizontal shear!
    has_real_depth = bool(args.depth and args.depth.is_file())
    if has_real_depth:
        print(f"2) Using provided metric depth map: {args.depth}")
        raw_dep = load_l(args.depth, (W, H), Image.Resampling.LANCZOS)
        smooth_dep = bilateral_smooth_depth(raw_dep, radius=4, sigma_s=3.0, sigma_r=22.0)
    else:
        print("2) No --depth provided -> running object-coherent sky/midground/framing decomposition (ZERO roof/wall shear!)")
        print("   Tip: Pass Nano Banana 3 --depth + --normal + --l0-plate for full 5-plane per-building parallax.")
        sky_m = detect_sky_and_horizon(master)
        l3_fb, l4_fb = detect_corner_framing(master, sky_m)
        raw_dep = estimate_coherent_fallback_depth(master, sky_m, l3_fb, l4_fb)
        smooth_dep = raw_dep.copy()
    Image.fromarray(np.clip(raw_dep, 0, 255).astype(np.uint8), "L").save(out_dir / "raw_depth_640.png")
    Image.fromarray(np.clip(smooth_dep, 0, 255).astype(np.uint8), "L").save(out_dir / "smooth_depth_640.png")

    # Normals: NB3 normal map OR Sobel + macro depth-slope fallback
    if args.normal and args.normal.is_file():
        print(f"3) Using provided 3D surface normal map: {args.normal}")
        raw_nrm_smooth = load_rgb(args.normal, (W, H), Image.Resampling.LANCZOS)
        raw_nrm_pix = load_rgb(args.normal, (W, H), Image.Resampling.NEAREST)
        nrm_smooth_u8 = normalize_normal_map(raw_nrm_smooth)
        nrm_pix_u8 = normalize_normal_map(raw_nrm_pix)
    else:
        print("3) No --normal provided -> generating relief 3D normals from image + depth (pass NB3 --normal for best lighting!)")
        nrm_pix_u8 = estimate_normals_from_rgb_depth(master, smooth_dep)
        nrm_smooth_u8 = np.asarray(Image.fromarray(nrm_pix_u8, "RGB").filter(ImageFilter.GaussianBlur(1.5)), dtype=np.uint8)
    Image.fromarray(nrm_smooth_u8, "RGB").save(out_dir / "raw_normal_smooth.png")
    Image.fromarray(nrm_pix_u8, "RGB").save(out_dir / "pixel_normal_full.png")

    # Adaptive 5-layer depth decomposition (zero hardcoded coordinates, zero roof/wall shear!)
    print("4) Adaptive Z-plane decomposition + occlusion healing...")
    yy, xx = np.mgrid[0:H, 0:W]
    if has_real_depth:
        t1, t2, t3, t4 = find_depth_valley_thresholds(smooth_dep)
        t4 = min(t4, 222.0)  # Keep near overhanging top-corner foliage cleanly on L4
        print(f"   Valley-snapped depth thresholds: t1={t1:.0f}, t2={t2:.0f}, t3={t3:.0f}, t4={t4:.0f}")
        frame_zone = (yy < int(H * 0.30)) & ((xx < int(W * 0.26)) | (xx > int(W * 0.74)))
        l4_mask = remove_small_components(close_mask((smooth_dep >= t4) & frame_zone, 1), min_area=24)
        # Keep the center walkable hero band strictly on L2 (never accidentally pull the ground deck into L3!)
        walk_band_center = (np.abs(yy / float(H) - float(args.walk_y)) < 0.055) & (xx > int(W * 0.18)) & (xx < int(W * 0.82))
        l3_raw = (smooth_dep >= t3) & (~l4_mask) & (~walk_band_center)
        l3_mask = fill_small_holes(remove_small_components(close_mask(l3_raw, 1), min_area=32), max_hole_area=240)
        l2_raw = (smooth_dep >= t2) & (~l4_mask)
        l2_mask = fill_small_holes(remove_small_components(close_mask(l2_raw, 1), min_area=32), max_hole_area=320)
        if args.l1_plate and args.l1_plate.is_file():
            l1_src = load_rgb(args.l1_plate, (W, H), Image.Resampling.LANCZOS)
        else:
            l1_src = inpaint_occluded_pixels(master, dilate_mask(l2_mask | l3_mask | l4_mask, 2), iters=22)
        if args.l0_plate and args.l0_plate.is_file():
            l0_src = load_rgb(args.l0_plate, (W, H), Image.Resampling.LANCZOS)
        else:
            l0_src = inpaint_occluded_pixels(master, dilate_mask((smooth_dep >= t1), 2), iters=30)
        is_flat_water = (nrm_pix_u8[..., 1] > 220) & (nrm_pix_u8[..., 2] < 190) & (np.abs(nrm_pix_u8[..., 0].astype(np.int16) - 128) < 32)
        if args.l1_plate and args.l1_plate.is_file() and args.l0_plate and args.l0_plate.is_file():
            diff_10 = np.abs(l1_src - l0_src).mean(axis=-1)
            l1_raw = ((diff_10 > 16.0) & (~is_flat_water)) | ((smooth_dep >= t1) & (smooth_dep < t2) & (~is_flat_water))
        else:
            l1_raw = (smooth_dep >= t1) & (~l4_mask) & (~is_flat_water)
        l1_mask = fill_small_holes(remove_small_components(close_mask(l1_raw, 1), min_area=32), max_hole_area=320)
        l2_src = inpaint_occluded_pixels(master, dilate_mask(l3_mask | l4_mask, 1) & l2_mask, iters=18)
    else:
        # Single-image-only mode: keep ALL midground buildings/roofs/trees 100% intact on L2!
        # L0 = ghost-free sunset/sky backdrop (z=-5.2), L1 = empty (no mid-building cuts!), L2 = unified intact scene (z=0.0),
        # L3 = organic bottom-corner framing bushes (z=+0.95), L4 = top-corner overhanging sky branches (z=+2.15).
        l4_mask = l4_fb
        l3_mask = l3_fb
        l2_mask = (~sky_m) & (~l4_mask)
        l2_mask = fill_small_holes(remove_small_components(close_mask(l2_mask, 1), min_area=32), max_hole_area=400)
        l1_mask = np.zeros((H, W), dtype=bool)
        if args.l0_plate and args.l0_plate.is_file():
            l0_src = load_rgb(args.l0_plate, (W, H), Image.Resampling.LANCZOS)
        else:
            l0_src = fill_sky_backdrop(master, sky_m)
        l1_src = l0_src.copy()
        l2_src = inpaint_occluded_pixels(master, dilate_mask(l3_mask | l4_mask, 1) & l2_mask, iters=18)
    l0_mask = np.ones((H, W), dtype=bool)

    print("5) Locking all 5 layers to shared 96-color zero-dither palette & baking maps...")
    pal = build_shared_palette([master, l0_src, l1_src], n_colors=88)

    layer_defs = [
        ("L0_sky_mountains", l0_src, l0_mask),
        ("L1_harbor_village", l1_src, l1_mask),
        ("L2_stone_bridge", l2_src, l2_mask),
        ("L3_near_props", master, l3_mask),
        ("L4_fg_branches", master, l4_mask),
    ]

    fg_occ_for_l0 = dilate_mask(l1_mask | l2_mask | l3_mask | l4_mask, 2)
    flat_nrm = np.array([128, 128, 255], dtype=np.uint8)
    preview_tiles = []

    for lname, src_rgb, mask in layer_defs:
        q_rgb = quantize_nodither(src_rgb, pal)
        if lname != "L0_sky_mountains":
            q_rgb = decontaminate_edge(q_rgb, mask)
        rgba = np.zeros((H, W, 4), dtype=np.uint8)
        rgba[mask, :3] = q_rgb[mask]
        rgba[mask, 3] = 255
        Image.fromarray(rgba, "RGBA").save(out_dir / f"{lname}.png")

        nrm_out = np.zeros((H, W, 3), dtype=np.uint8)
        nrm_out[:] = flat_nrm
        if lname == "L0_sky_mountains":
            keep_n = mask & (~fg_occ_for_l0)
            nrm_out[keep_n] = nrm_pix_u8[keep_n]
        else:
            nrm_out[mask] = nrm_pix_u8[mask]
        Image.fromarray(nrm_out, "RGB").save(out_dir / f"{lname}_normal.png")

        emi = detect_emissive(q_rgb.astype(np.float32), mask)
        Image.fromarray(emi, "L").save(out_dir / f"{lname}_emissive.png")

        # Checkerboard QA tile
        chk = (((xx // 8) + (yy // 8)) % 2 == 0)
        bg = np.where(chk[..., None], np.array([175, 42, 138], np.float32), np.array([115, 26, 94], np.float32))
        a = rgba[..., 3:4].astype(np.float32) / 255.0
        comp = np.clip(rgba[..., :3].astype(np.float32) * a + bg * (1.0 - a), 0, 255).astype(np.uint8)
        preview_tiles.append((lname, Image.fromarray(comp, "RGB"), mask.mean() * 100.0))

    # Seamless 256x256 FBM noise tile
    Image.fromarray(generate_seamless_noise_256(), "RGB").save(out_dir / "noise_tile_256.png")

    # Hero sprite sheet: custom --hero-sheet or copy bundled default Lantern Traveler
    if args.hero_sheet and args.hero_sheet.is_file():
        print(f"6) Extracting custom 4-frame hero sheet: {args.hero_sheet}")
        extract_hero_from_sheet(args.hero_sheet, out_dir)
    else:
        print("6) Copying bundled 4-frame Lantern Traveler sprite sheet...")
        default_assets = REPO_ROOT / "godot_project" / "assets"
        for fn in ("hero_walk_sheet.png", "hero_normal_sheet.png", "hero_emissive_sheet.png"):
            shutil.copy2(default_assets / fn, out_dir / fn)

    # Auto-detect scene lights, sky god-ray origin, and walkable ground height -> scene_config.json
    print("7) Auto-detecting scene lights, sky god-ray origin & walkable ground -> scene_config.json")
    cfg = auto_detect_scene_lights(master, l2_mask, l3_mask, float(np.clip(args.walk_y, 0.42, 0.90)))
    cfg["title"] = title
    cfg["water_y"] = round(float(args.water_y), 4)
    (out_dir / "scene_config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    # Save 3x2 QA overview sheet (L0..L4 + smoothed depth)
    tw, th = 426, 240
    sheet = Image.new("RGB", (tw * 3, th * 2), (10, 14, 24))
    dr = ImageDraw.Draw(sheet)
    dep_rgb = Image.fromarray(np.clip(smooth_dep, 0, 255).astype(np.uint8), "L").convert("RGB")
    tiles_6 = [(n, im, f"{n} ({pct:.1f}%)") for n, im, pct in preview_tiles] + [
        ("smooth_depth", dep_rgb, f"Smoothed Depth | lights={cfg['detected_lights_count']} | walk_y={cfg['walk_y']}")
    ]
    for idx, (_, im, label) in enumerate(tiles_6):
        r_i, c_i = divmod(idx, 3)
        sheet.paste(im.resize((tw, th), Image.Resampling.NEAREST), (c_i * tw, r_i * th))
        dr.rectangle([c_i * tw + 6, r_i * th + 6, c_i * tw + 310, r_i * th + 26], fill=(8, 12, 22))
        dr.text((c_i * tw + 12, r_i * th + 10), label, fill=(235, 244, 255))
    sheet.save(out_dir / "qa_layers_overview.png")

    # Build standalone offline WebGL2 HTML5 preview!
    print("8) Bundling standalone zero-CDN WebGL2 playable preview...")
    out_html = build_generic_webgl2_preview(out_dir, cfg, title)

    if args.install_godot:
        godot_assets = REPO_ROOT / "godot_project" / "assets"
        backup = REPO_ROOT / "godot_project" / "assets_twilight_bridge_backup"
        if not backup.is_dir():
            backup.mkdir(parents=True, exist_ok=True)
            for p in godot_assets.iterdir():
                if p.is_file() and not p.name.endswith(".import"):
                    shutil.copy2(p, backup / p.name)
            print(f"   Backed up default Twilight Lantern Bridge demo -> {backup}")
        for p in out_dir.iterdir():
            if p.suffix in (".png", ".json") and p.name != "qa_layers_overview.png":
                shutil.copy2(p, godot_assets / p.name)
        print(f"   Installed custom scene into {godot_assets} (run --restore-demo anytime to revert!)")

    print("\nDONE!")
    print(f"  QA Layers Overview : {out_dir / 'qa_layers_overview.png'}")
    print(f"  Scene Config       : {out_dir / 'scene_config.json'}")
    print(f"  Playable WebGL2 Lab: {out_html}  ({out_html.stat().st_size / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()
