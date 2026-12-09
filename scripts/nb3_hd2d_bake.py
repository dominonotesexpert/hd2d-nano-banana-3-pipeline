#!/usr/bin/env python3
"""Deterministic Nano Banana 3 -> HD-2D Pixel Asset Baker (640x360 Native Tier).

Takes the 5 real Nano Banana 3 outputs in assets/raw_nb3/:
  - master_concept.png         (1344x756 single 2D concept art)
  - raw_normal.png             (1344x756 Vision Banana camera-space 3D surface normals)
  - raw_depth.png              (1344x756 Vision Banana monocular metric depth)
  - plate_L0_sky_mountains.png (1344x756 Layer 0 inpainted sky/mountains/fjord)
  - plate_L1_village_healed.png(1344x756 Layer 1 inpainted harbor town & cliff)
  - hero_traveler_sheet.png    (1344x756 4-frame Lantern Traveler sprite sheet)

Produces production-ready, zero-halo, palette-locked 640x360 HD-2D assets in assets/baked/
and copies them into godot_project/assets/ + generates visual QA sheets in frames/qa/.
"""

from __future__ import annotations

import json
import os
import shutil
from collections import deque
from pathlib import Path
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path("/Volumes/SignalAtlasForX/ContentLab/2026-12-09-hd2d-nano-banana-3-pipeline")
RAW = ROOT / "assets" / "raw_nb3"
BAKED = ROOT / "assets" / "baked"
GODOT_ASSETS = ROOT / "godot_project" / "assets"
QA = ROOT / "frames" / "qa"

W, H = 640, 360


def resize_rgb(path: Path, size: Tuple[int, int] = (W, H), method=Image.Resampling.LANCZOS) -> np.ndarray:
    im = Image.open(path).convert("RGB").resize(size, method)
    return np.asarray(im, dtype=np.float32)


def resize_l(path: Path, size: Tuple[int, int] = (W, H), method=Image.Resampling.LANCZOS) -> np.ndarray:
    im = Image.open(path).convert("L").resize(size, method)
    return np.asarray(im, dtype=np.float32)


def poly_y_curve(xs: np.ndarray, pts: List[Tuple[float, float]]) -> np.ndarray:
    px = np.array([p[0] for p in pts], dtype=np.float32)
    py = np.array([p[1] for p in pts], dtype=np.float32)
    return np.interp(xs, px, py)


def dilate_mask(mask: np.ndarray, r: int = 1) -> np.ndarray:
    im = Image.fromarray((mask.astype(np.uint8)) * 255, "L")
    for _ in range(r):
        im = im.filter(ImageFilter.MaxFilter(3))
    return np.asarray(im) > 127


def erode_mask(mask: np.ndarray, r: int = 1) -> np.ndarray:
    im = Image.fromarray((mask.astype(np.uint8)) * 255, "L")
    for _ in range(r):
        im = im.filter(ImageFilter.MinFilter(3))
    return np.asarray(im) > 127


def close_mask(mask: np.ndarray, r: int = 1) -> np.ndarray:
    return erode_mask(dilate_mask(mask, r), r)


def open_mask(mask: np.ndarray, r: int = 1) -> np.ndarray:
    return dilate_mask(erode_mask(mask, r), r)


def keep_connected_to_seeds(mask: np.ndarray, seeds: List[Tuple[int, int]]) -> np.ndarray:
    h, w = mask.shape
    vis = np.zeros((h, w), dtype=bool)
    q = deque()
    for sx, sy in seeds:
        if 0 <= sx < w and 0 <= sy < h and mask[sy, sx] and not vis[sy, sx]:
            vis[sy, sx] = True
            q.append((sx, sy))
    while q:
        x, y = q.popleft()
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h and mask[ny, nx] and not vis[ny, nx]:
                vis[ny, nx] = True
                q.append((nx, ny))
    return vis


def remove_small_components(mask: np.ndarray, min_area: int = 24) -> np.ndarray:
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


def fill_small_holes(mask: np.ndarray, max_hole_area: int = 120) -> np.ndarray:
    inv = ~mask
    h, w = mask.shape
    vis = np.zeros((h, w), dtype=bool)
    out = mask.copy()
    for y in range(h):
        for x in range(w):
            if inv[y, x] and not vis[y, x]:
                q = deque([(x, y)])
                vis[y, x] = True
                comp = [(x, y)]
                touches_border = (x == 0 or y == 0 or x == w - 1 or y == h - 1)
                while q:
                    cx, cy = q.popleft()
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if 0 <= nx < w and 0 <= ny < h and inv[ny, nx] and not vis[ny, nx]:
                            vis[ny, nx] = True
                            if nx == 0 or ny == 0 or nx == w - 1 or ny == h - 1:
                                touches_border = True
                            q.append((nx, ny))
                            comp.append((nx, ny))
                if not touches_border and len(comp) <= max_hole_area:
                    for cx, cy in comp:
                        out[cy, cx] = True
    return out


def bilateral_smooth_depth(d: np.ndarray, radius: int = 4, sigma_s: float = 3.0, sigma_r: float = 22.0) -> np.ndarray:
    """Edge-preserving bilateral filter to strip ink brick-lines while keeping layer silhouettes sharp!"""
    h, w = d.shape
    # First remove thin dark ink lines (morphological closing on depth inside objects where d > 25)
    d_im = Image.fromarray(np.clip(d, 0, 255).astype(np.uint8), "L")
    # 3x3 max then min removes 1px black mortar ink grooves without expanding into sky!
    d_closed = np.asarray(d_im.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3)), dtype=np.float32)
    # Only apply closing where original depth wasn't sky (d > 15)
    d_clean = np.where(d > 15.0, np.maximum(d, d_closed * 0.85 + d * 0.15), d)

    pad = radius
    dp = np.pad(d_clean, pad, mode="edge")
    acc = np.zeros_like(d_clean, dtype=np.float32)
    wsum = np.zeros_like(d_clean, dtype=np.float32)
    inv_2s2 = 1.0 / (2.0 * sigma_s * sigma_s)
    inv_2r2 = 1.0 / (2.0 * sigma_r * sigma_r)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            ws = np.exp(-(dx * dx + dy * dy) * inv_2s2)
            nbr = dp[pad + dy : pad + dy + h, pad + dx : pad + dx + w]
            diff = nbr - d_clean
            wr = np.exp(-(diff * diff) * inv_2r2)
            wt = ws * wr
            acc += nbr * wt
            wsum += wt
    return np.clip(acc / np.maximum(wsum, 1e-6), 0.0, 255.0)


def normalize_normal_map(n_rgb: np.ndarray) -> np.ndarray:
    """Re-normalize RGB normal map to strict unit vectors in [0..255], ensuring Z >= 0.15."""
    v = (n_rgb / 255.0) * 2.0 - 1.0
    v[..., 2] = np.clip(v[..., 2], 0.15, 1.0)
    norm = np.linalg.norm(v, axis=-1, keepdims=True)
    v = v / np.maximum(norm, 1e-6)
    return np.clip((v * 0.5 + 0.5) * 255.0, 0.0, 255.0).astype(np.uint8)


def detect_emissive_mask(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Extract warm blazing lantern/window/brazier/moon glow mask (0..255)."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    # Warm golden-amber lanterns, glowing tavern windows, brazier flame
    warm = (r > 158) & (g > 96) & ((r - b) > 48)
    # Bright white-gold flame/lantern/window cores
    core = (r > 215) & (g > 165) & (b > 75) & ((r - b) > 30)
    # Crescent moon in upper sky
    ys = np.arange(rgb.shape[0])[:, None]
    moon = (ys < 90) & (r > 170) & (g > 170) & (b > 135)
    em = np.zeros(rgb.shape[:2], dtype=np.float32)
    em[warm] = np.clip((r[warm] - 148.0) / 85.0, 0.35, 0.96)
    em[core] = 1.0
    em[moon] = np.clip((r[moon] - 160.0) / 85.0, 0.45, 1.0)
    em[~mask] = 0.0
    return np.clip(em * 255.0, 0, 255).astype(np.uint8)


def build_shared_palette(images_rgb: List[np.ndarray], n_colors: int = 88) -> np.ndarray:
    """Build a crisp shared pixel-art palette using Pillow FastOctree + protected glowing amber/gold/indigo anchors."""
    # Combine master + L0 + L1 into a training strip so every layer shares identical color harmony
    strip = np.concatenate([np.clip(im, 0, 255).astype(np.uint8) for im in images_rgb], axis=0)
    pil_strip = Image.fromarray(strip, "RGB")
    q = pil_strip.quantize(colors=n_colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pal_raw = q.getpalette()[: n_colors * 3]
    pal = np.array(pal_raw, dtype=np.float32).reshape(-1, 3)

    # Inject protected high-saturation key accents so glowing lanterns, fire, moon, and deep outlines never dull
    anchors = np.array(
        [
            [14, 18, 34],    # deep twilight outline ink
            [24, 34, 62],    # night shadow blue
            [255, 246, 200], # blazing flame/moon core
            [255, 206, 102], # warm amber lantern
            [255, 146, 48],  # brazier orange fire
            [228, 128, 52],  # warm stone bounce
            [68, 138, 128],  # mossy teal accent
            [114, 198, 214], # traveler cyan scarf
        ],
        dtype=np.float32,
    )
    pal = np.vstack([pal, anchors])
    return pal


def quantize_to_palette_nodither(rgb: np.ndarray, pal: np.ndarray) -> np.ndarray:
    """Zero-dither perceptual-weighted nearest palette quantization (crisp 16/32-bit pixel art!)."""
    # Perceptual RGB weights (2, 4, 3)
    h, w, _ = rgb.shape
    flat = rgb.reshape(-1, 3).astype(np.float32)
    w_rgb = np.array([2.0, 4.0, 3.0], dtype=np.float32)
    # Chunked distance to stay super fast and low-memory
    out = np.empty_like(flat, dtype=np.uint8)
    chunk = 16384
    for i in range(0, flat.shape[0], chunk):
        pts = flat[i : i + chunk]
        diff = pts[:, None, :] - pal[None, :, :]
        d2 = np.sum(diff * diff * w_rgb[None, None, :], axis=-1)
        idx = np.argmin(d2, axis=-1)
        out[i : i + chunk] = np.clip(pal[idx], 0, 255).astype(np.uint8)
    return out.reshape(h, w, 3)


def decontaminate_edge_rgb(rgb: np.ndarray, mask: np.ndarray, darken: float = 0.85) -> np.ndarray:
    """Prevent bright sky/water bleeding on 1px outer silhouette border; keep dark pixel-art contour crisp."""
    out = rgb.copy()
    eroded = erode_mask(mask, 1)
    border = mask & (~eroded)
    # Pull any overly bright sky-blue edge pixels slightly toward interior neighbor color
    pad = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
    pm = np.pad(eroded, ((1, 1), (1, 1)), mode="constant", constant_values=False)
    by, bx = np.where(border)
    for y, x in zip(by, bx):
        # Average valid interior neighbors
        acc = np.zeros(3, dtype=np.float32)
        cnt = 0
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if pm[y + 1 + dy, x + 1 + dx]:
                    acc += pad[y + 1 + dy, x + 1 + dx]
                    cnt += 1
        if cnt > 0:
            nbr = acc / cnt
            # Blend 55% original + 45% interior slightly darkened for crisp dark silhouette edge
            out[y, x] = np.clip(rgb[y, x] * 0.55 + nbr * 0.45 * darken, 0, 255)
    return out


def extract_hero_sprites() -> dict:
    """Cleanly extract 4 walk-cycle frames of Lantern Traveler from hero_traveler_sheet.png."""
    im = Image.open(RAW / "hero_traveler_sheet.png").convert("RGBA")
    arr = np.asarray(im, dtype=np.float32)
    rh, rw = arr.shape[:2]
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]

    # Magenta detector: high R, low G, high B
    is_mag = (r > 155) & (b > 155) & (g < 115) & ((r - g) > 70) & ((b - g) > 70)

    # Flood-fill outer background from borders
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

    # Also remove enclosed bright-magenta holes (e.g., between arm & torso or lantern handle)
    strict_mag = (r > 195) & (b > 195) & (g < 75)
    fg = (~bg) & (~strict_mag)

    # Find 4 horizontal sprite bounding boxes via column projection
    col_any = fg.any(axis=0)
    spans = []
    in_s = False
    s0 = 0
    for x in range(rw):
        if col_any[x] and not in_s:
            in_s = True
            s0 = x
        elif not col_any[x] and in_s:
            in_s = False
            if x - s0 > 60:
                spans.append((s0, x))
    if in_s and rw - s0 > 60:
        spans.append((s0, rw))
    assert len(spans) == 4, f"Expected 4 hero frames, got {len(spans)}: {spans}"

    # Despill any magenta fringe on fg pixels
    rgb_clean = arr[..., :3].copy()
    fringe = fg & (r > 120) & (b > 120) & (g < 95) & ((r - g) > 45) & ((b - g) > 45)
    # Replace fringe pixels with dark indigo outline ink
    rgb_clean[fringe] = np.array([22.0, 26.0, 48.0], dtype=np.float32)

    # Target logical sprite cell: 64x64 with hero height ~52px anchored at bottom y=61
    CELL = 64
    TARGET_H = 52
    sheet_col = Image.new("RGBA", (CELL * 4, CELL), (0, 0, 0, 0))
    sheet_nrm = Image.new("RGBA", (CELL * 4, CELL), (128, 128, 255, 0))
    sheet_emi = Image.new("RGBA", (CELL * 4, CELL), (0, 0, 0, 0))

    # Compute uniform scale from median raw frame height so character doesn't shrink/grow between frames
    raw_boxes = []
    for x0, x1 in spans:
        sub_fg = fg[:, x0:x1]
        ys = np.where(sub_fg.any(axis=1))[0]
        y0, y1 = int(ys[0]), int(ys[-1]) + 1
        raw_boxes.append((x0, y0, x1, y1))
    med_h = float(np.median([b[3] - b[1] for b in raw_boxes]))
    scale = TARGET_H / med_h

    lantern_anchors = []
    for i, (x0, y0, x1, y1) in enumerate(raw_boxes):
        crop_rgb = rgb_clean[y0:y1, x0:x1]
        crop_a = (fg[y0:y1, x0:x1].astype(np.uint8)) * 255
        rgba = np.dstack([np.clip(crop_rgb, 0, 255).astype(np.uint8), crop_a])
        im_c = Image.fromarray(rgba, "RGBA")
        nw = max(1, int(round((x1 - x0) * scale)))
        nh = max(1, int(round((y1 - y0) * scale)))
        # Downscale cleanly then harden binary alpha and despill
        im_r = im_c.resize((nw, nh), Image.Resampling.BOX)
        ra = np.asarray(im_r, dtype=np.float32)
        mask = ra[..., 3] >= 120
        # Un-premultiply/clean semi-transparent border pixels
        ra[..., 3] = np.where(mask, 255, 0)
        # Re-clean any residual pink on border
        rr, gg, bb = ra[..., 0], ra[..., 1], ra[..., 2]
        pink = mask & (rr > 135) & (bb > 135) & (gg < 100) & ((rr - gg) > 40) & ((bb - gg) > 40)
        ra[pink, :3] = np.array([22.0, 26.0, 48.0])

        # Center horizontally, align bottom baseline to y = CELL - 2
        ox = (CELL - nw) // 2
        oy = (CELL - 2) - nh
        cell_arr = np.zeros((CELL, CELL, 4), dtype=np.uint8)
        y_src0 = max(0, -oy)
        y_dst0 = max(0, oy)
        copy_h = min(nh - y_src0, CELL - y_dst0)
        x_src0 = max(0, -ox)
        x_dst0 = max(0, ox)
        copy_w = min(nw - x_src0, CELL - x_dst0)
        cell_arr[y_dst0 : y_dst0 + copy_h, x_dst0 : x_dst0 + copy_w] = np.clip(
            ra[y_src0 : y_src0 + copy_h, x_src0 : x_src0 + copy_w], 0, 255
        ).astype(np.uint8)

        # Build crisp 3D pixel normal map for the hero (cylindrical body + bevel + lantern)
        cmask = cell_arr[..., 3] > 128
        ys_c, xs_c = np.where(cmask)
        cx_body = float(np.median(xs_c)) if len(xs_c) else CELL * 0.5
        cy_body = float(np.median(ys_c)) if len(ys_c) else CELL * 0.5
        yy, xx = np.mgrid[0:CELL, 0:CELL].astype(np.float32)
        nx = np.clip((xx - cx_body) / 14.0, -0.75, 0.75)
        ny = np.clip(-(yy - cy_body) / 22.0, -0.55, 0.75)
        nz = np.sqrt(np.clip(1.0 - nx * nx * 0.65 - ny * ny * 0.45, 0.25, 1.0))
        # Subtle pixel-height bump from luminance so armor/cloak folds catch light
        lum = (0.299 * cell_arr[..., 0] + 0.587 * cell_arr[..., 1] + 0.114 * cell_arr[..., 2]) / 255.0
        gx = np.zeros_like(lum)
        gy = np.zeros_like(lum)
        gx[:, 1:-1] = (lum[:, 2:] - lum[:, :-2]) * 0.65
        gy[1:-1, :] = -(lum[2:, :] - lum[:-2, :]) * 0.65
        v = np.stack([nx + gx, ny + gy, nz], axis=-1)
        v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
        n_cell = np.zeros((CELL, CELL, 4), dtype=np.uint8)
        n_cell[..., :3] = np.clip((v * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
        n_cell[..., 3] = cell_arr[..., 3]
        n_cell[~cmask, :3] = np.array([128, 128, 255], dtype=np.uint8)

        # Hero lantern emissive mask (strictly right-hand brass lantern glass core, never face!)
        cr, cg, cb = cell_arr[..., 0].astype(np.float32), cell_arr[..., 1].astype(np.float32), cell_arr[..., 2].astype(np.float32)
        is_lan = cmask & (xx >= cx_body + 10) & (yy >= 27) & (cr > 200) & (cg > 150) & ((cr - cb) > 45)
        e_cell = np.zeros((CELL, CELL, 4), dtype=np.uint8)
        e_cell[is_lan] = np.array([255, 224, 130, 255], dtype=np.uint8)
        if is_lan.any():
            ly, lx = np.where(is_lan)
            lantern_anchors.append((float(lx.mean()) / CELL, float(ly.mean()) / CELL))
        else:
            lantern_anchors.append((0.76, 0.55))

        sheet_col.paste(Image.fromarray(cell_arr, "RGBA"), (i * CELL, 0))
        sheet_nrm.paste(Image.fromarray(n_cell, "RGBA"), (i * CELL, 0))
        sheet_emi.paste(Image.fromarray(e_cell, "RGBA"), (i * CELL, 0))
        Image.fromarray(cell_arr, "RGBA").save(BAKED / f"hero_walk_{i}.png")

    sheet_col.save(BAKED / "hero_walk_sheet.png")
    sheet_nrm.save(BAKED / "hero_normal_sheet.png")
    sheet_emi.save(BAKED / "hero_emissive_sheet.png")
    return {"cell": CELL, "frames": 4, "lantern_anchors": lantern_anchors}


def make_checker(w: int, h: int, sq: int = 8) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w]
    chk = ((xx // sq) + (yy // sq)) % 2 == 0
    bg = np.zeros((h, w, 3), dtype=np.uint8)
    bg[chk] = [195, 36, 150]
    bg[~chk] = [125, 22, 102]
    return bg


def composite_on_checker(rgba: np.ndarray) -> Image.Image:
    h, w = rgba.shape[:2]
    bg = make_checker(w, h, 8).astype(np.float32)
    a = rgba[..., 3:4].astype(np.float32) / 255.0
    out = rgba[..., :3].astype(np.float32) * a + bg * (1.0 - a)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def main() -> None:
    BAKED.mkdir(parents=True, exist_ok=True)
    GODOT_ASSETS.mkdir(parents=True, exist_ok=True)
    QA.mkdir(parents=True, exist_ok=True)

    print("1) Loading raw Nano Banana 3 plates & perception maps...")
    master = resize_rgb(RAW / "master_concept.png", (W, H), Image.Resampling.LANCZOS)
    p_l0 = resize_rgb(RAW / "plate_L0_sky_mountains.png", (W, H), Image.Resampling.LANCZOS)
    p_l1 = resize_rgb(RAW / "plate_L1_village_healed.png", (W, H), Image.Resampling.LANCZOS)
    raw_nrm = resize_rgb(RAW / "raw_normal.png", (W, H), Image.Resampling.LANCZOS)
    raw_dep = resize_l(RAW / "raw_depth.png", (W, H), Image.Resampling.LANCZOS)

    # Save raw 640x360 smooth normal & raw depth for Pitfall #1 and Pitfall #2 live engine comparisons!
    Image.fromarray(np.clip(master, 0, 255).astype(np.uint8), "RGB").save(BAKED / "master_640.png")
    Image.fromarray(normalize_normal_map(raw_nrm), "RGB").save(BAKED / "raw_normal_smooth.png")
    Image.fromarray(np.clip(raw_dep, 0, 255).astype(np.uint8), "L").save(BAKED / "raw_depth_640.png")

    # Save pixel-snapped unit normal map (nearest downsampled directly from 1344x756 -> 640x360)
    raw_nrm_nearest = resize_rgb(RAW / "raw_normal.png", (W, H), Image.Resampling.NEAREST)
    pix_nrm_full = normalize_normal_map(raw_nrm_nearest)
    Image.fromarray(pix_nrm_full, "RGB").save(BAKED / "pixel_normal_full.png")

    # Bilateral-smoothed ink-free depth map (Fix #1 companion map for Haze + Tilt-Shift DoF)
    smooth_dep = bilateral_smooth_depth(raw_dep, radius=4, sigma_s=3.0, sigma_r=22.0)
    Image.fromarray(np.clip(smooth_dep, 0, 255).astype(np.uint8), "L").save(BAKED / "smooth_depth_640.png")

    print("2) Building shared 96-color HD-2D twilight pixel palette...")
    pal = build_shared_palette([master, p_l0, p_l1], n_colors=88)

    yy, xx = np.mgrid[0:H, 0:W]
    diff_m_l1 = np.abs(master - p_l1).mean(axis=-1)
    diff_l1_l0 = np.abs(p_l1 - p_l0).mean(axis=-1)

    # Identify canal water via normal map (flat upward green: G > 225, B < 185, R ~ 130)
    is_water_norm = (raw_nrm[..., 1] > 220) & (raw_nrm[..., 2] < 188) & (np.abs(raw_nrm[..., 0] - 132) < 30)

    # -----------------------------------------------------------------------
    # LAYER 4: Extreme Foreground Overhanging Pine Branches (top-left & top-right)
    # -----------------------------------------------------------------------
    print("3) Extracting Layer 4 (Extreme Foreground Overhanging Pine Branches)...")
    l4_raw = (raw_dep > 205) & (yy < 95) & ((xx < 165) | (xx > 488))
    # Seeded from top-left and top-right corners so zero stray bright spots enter
    seeds_l4 = [(0, 0), (10, 0), (40, 0), (80, 0), (W - 1, 0), (W - 20, 0), (W - 60, 0), (W - 1, 30), (0, 30)]
    l4_mask = keep_connected_to_seeds(dilate_mask(l4_raw, 1), seeds_l4) & (raw_dep > 180)
    l4_mask = remove_small_components(l4_mask, min_area=12)

    # -----------------------------------------------------------------------
    # LAYER 1: Mid-Far Harbor Village + Clocktower + Seawall + Right Cliff Cottages
    # -----------------------------------------------------------------------
    print("4) Extracting Layer 1 (Harbor Village + Clocktower + Cliff Cottages)...")
    # Waterline polylines traced cleanly from grid_L1_640.png & zoomed pier/cliff crops!
    left_waterline = poly_y_curve(
        np.arange(W, dtype=np.float32),
        [(0, 277), (35, 260), (75, 245), (125, 231), (182, 214), (206, 214), (242, 204), (288, 198), (308, 196)],
    )
    right_waterline = poly_y_curve(
        np.arange(W, dtype=np.float32),
        [(372, 193), (400, 196), (445, 197), (510, 200), (565, 205), (610, 206), (639, 206)],
    )

    in_left_town_zone = (xx <= 308) & (yy <= left_waterline[None, :]) & (yy >= 44)
    in_right_cliff_zone = (xx >= 372) & (yy <= right_waterline[None, :]) & (yy >= 82)

    # Strict architectural / cliff diff against L0 (NEVER grab rectangular mist/sky boxes around pier lamp or cliff slope!)
    l1_diff_strong = diff_l1_l0 > 13.0
    # Solid stone foundation fill ONLY strictly inside solid masonry / interior cliff rock (NOT open bay air!)
    solid_left_wall = (xx <= 284) & (yy >= 162) & (yy <= left_waterline[None, :])
    solid_pier_deck = (xx >= 280) & (xx <= 307) & (yy >= 177) & (yy <= left_waterline[None, :]) & (diff_l1_l0 > 11.0)
    solid_right_cliff = (xx >= 425) & (yy >= 148) & (yy <= right_waterline[None, :])

    l1_cand = ((in_left_town_zone | in_right_cliff_zone) & l1_diff_strong) | solid_left_wall | solid_pier_deck | solid_right_cliff
    # Protect upper sky & far mountain peaks above roofs
    l1_cand &= ~((yy < 155) & (diff_l1_l0 < 10.5))
    # Tight cutout for the charming wooden far-quay lamppost on tip of left pier (NO square mist halo!)
    pier_air_box = (xx >= 285) & (xx <= 311) & (yy >= 140) & (yy <= 176)
    l1_cand &= ~(pier_air_box & (diff_l1_l0 < 18.0))
    # Clean small specks & fill window/door interior holes
    l1_cand = close_mask(l1_cand, 1)
    l1_cand = fill_small_holes(l1_cand, max_hole_area=600)
    # Keep only connected main village masses anchored to left seawall and right cliff
    seeds_l1 = [(100, 175), (185, 160), (260, 175), (296, 184), (470, 170), (540, 160), (610, 170)]
    l1_mask = keep_connected_to_seeds(l1_cand, seeds_l1)
    l1_mask = remove_small_components(l1_mask, min_area=10)

    # -----------------------------------------------------------------------
    # LAYER 3: Near Foreground Hero Props (IN FRONT of walking hero!)
    #   - Left cluster: wooden signpost, barrels, brazier, near foreground stone corner
    #   - Right cluster: stone archway FRONT pillar + upper arch + gnarled pine + right rocky bank
    # -----------------------------------------------------------------------
    print("5) Extracting Layer 3 (Near Foreground Props & Walk-Through Archway Front)...")
    # Left foreground ledge + signpost + barrels + brazier (bottom-left)
    left_ledge_top = poly_y_curve(
        np.arange(W, dtype=np.float32),
        [(0, 294), (68, 294), (72, 270), (112, 266), (138, 278), (156, 296), (164, 360)],
    )
    l3_left_ledge = (xx <= 162) & (yy >= left_ledge_top[None, :])
    l3_signpost = (xx >= 24) & (xx <= 76) & (yy >= 302) & (yy <= 359) & ((raw_dep > 165) | (diff_m_l1 > 12))
    l3_barrels_brazier = (xx >= 70) & (xx <= 140) & (yy >= 254) & (yy <= 306) & ((raw_dep > 140) | (master[..., 0] > 175))
    l3_brazier_flame = (xx >= 112) & (xx <= 136) & (yy >= 254) & (yy <= 284) & (master[..., 0] > 145) & ((master[..., 0] - master[..., 2]) > 35)
    l3_left = close_mask(l3_left_ledge | l3_signpost | l3_barrels_brazier | l3_brazier_flame, 1)
    l3_left = fill_small_holes(l3_left, max_hole_area=400)
    l3_left = keep_connected_to_seeds(l3_left, [(50, 330), (120, 320)])

    # Right foreground cluster: gnarled pine tree + right rocky foreground bank + stone archway FRONT pillar & arch crown
    # Note: Keep ARCHWAY LEFT/BACK PILLAR (x=513..535, y=168..235) on L2 (behind hero) so hero walks THROUGH the arch!
    arch_zone = (xx >= 513) & (xx <= 589) & (yy >= 142) & (yy <= 268) & ((diff_m_l1 > 10.0) | (raw_dep > 140))
    arch_stone = arch_zone & (raw_dep > 132)
    arch_stone = close_mask(arch_stone, 1)
    l3_arch_front = arch_stone & ((xx >= 554) | (yy <= 172))

    # Gnarled twilight pine tree on right (x=554..639, y=110..286)
    pine_cand = (xx >= 554) & (xx <= 639) & (yy >= 110) & (yy <= 288) & ((raw_dep > 165) | (diff_m_l1 > 16.0))
    # Right foreground mossy cliff bank (solid rock/grass on right; water only left of curve!)
    right_bank_top = poly_y_curve(
        np.arange(W, dtype=np.float32),
        [(502, 360), (516, 304), (534, 272), (562, 265), (596, 262), (639, 262)],
    )
    l3_right_bank = (xx >= 502) & (yy >= right_bank_top[None, :])
    # Keep canal water edge clean only on left fringe (x < 548)
    l3_right_bank &= ~((xx < 548) & is_water_norm)

    l3_right_raw = l3_arch_front | pine_cand | l3_right_bank
    l3_right_raw = close_mask(l3_right_raw, 1)
    l3_right_raw = fill_small_holes(l3_right_raw, max_hole_area=600)
    l3_right = keep_connected_to_seeds(l3_right_raw, [(610, 320), (572, 220), (610, 180)])
    l3_right &= ~l4_mask

    l3_mask = l3_left | l3_right

    # -----------------------------------------------------------------------
    # LAYER 2: Hero Playable Arched Stone Bridge + 3 Razor-Clean Street Lanterns
    # -----------------------------------------------------------------------
    print("6) Extracting Layer 2 (Stone Bridge + 3 Razor-Clean Lanterns + Solid Piers)...")
    # Tight physical wrought-iron silhouette (NO hazy square glow blob around lantern glass!)
    # Each lantern head is strictly ~9px wide (center +- 4px) at y=156..180, pole is ~3px wide at y=180..216!
    lantern_mask = np.zeros((H, W), dtype=bool)
    for lx in (179, 319, 460):
        # Iron finial + hexagonal lantern glass head (strictly tight to metal cage!)
        head_box = (np.abs(xx - lx) <= 5) & (yy >= 156) & (yy <= 181)
        # Keep only bright lantern glass core OR crisp dark iron cage/cap inside head_box
        lum_m = 0.299 * master[..., 0] + 0.587 * master[..., 1] + 0.114 * master[..., 2]
        is_glass = (master[..., 0] > 185) & (master[..., 1] > 125) & (np.abs(xx - lx) <= 4)
        is_iron_cap = (lum_m < 82) & (np.abs(xx - lx) <= 5) & (diff_m_l1 > 12.0)
        head_m = head_box & (is_glass | is_iron_cap)
        head_m = close_mask(head_m, 1)
        # Slender wrought-iron post & stone pedestal base (x = lx +- 2 for post, lx +- 4 at base)
        post_box = (
            ((np.abs(xx - lx) <= 2) & (yy >= 180) & (yy <= 207))
            | ((np.abs(xx - lx) <= 4) & (yy >= 207) & (yy <= 218))
        )
        post_m = post_box & ((lum_m < 105) | (raw_dep > 130) | (yy >= 211))
        lantern_mask |= keep_connected_to_seeds(head_m | post_m, [(lx, 170), (lx, 214)])

    bridge_top = poly_y_curve(
        np.arange(W, dtype=np.float32),
        [(0, 224), (36, 224), (42, 200), (88, 200), (118, 214), (160, 212), (520, 212), (639, 212)],
    )
    bridge_body = yy >= bridge_top[None, :]
    # Subtract canal water ONLY inside the two arch openings & below pier waterlines
    arch_water = (xx >= 158) & (xx <= 535) & (yy >= 268) & (is_water_norm | (raw_dep < 132))
    bridge_body &= ~arch_water
    bottom_water = (yy >= 312) & (xx >= 155) & (xx <= 550) & (is_water_norm | (raw_dep < 130))
    bridge_body &= ~bottom_water
    # Protect all 3 stone bridge piers cleanly solid down to their water contact line!
    pier_solid = (
        (((xx >= 156) & (xx <= 176)) | ((xx >= 306) & (xx <= 333)) | ((xx >= 472) & (xx <= 496)))
        & (yy >= 260) & (yy <= 318) & (~is_water_norm) & (raw_dep > 118)
    )
    bridge_body |= pier_solid
    bridge_body &= ~((yy >= 319) & (xx >= 155) & (xx <= 550))

    # Back/left archway pillar stays on L2 behind hero so hero walks THROUGH the archway!
    l2_arch_back = arch_stone & (xx < 554) & (yy >= 166)

    l2_mask = bridge_body | lantern_mask | l2_arch_back
    l2_mask = close_mask(l2_mask, 1)
    l2_mask = fill_small_holes(l2_mask, max_hole_area=200)
    l2_mask &= ~l4_mask

    # Heal L2 RGB & Normal behind L3 right front archway pillar + pine (x=554..639, y=212..268)
    # using pixel-matched horizontal bridge deck & parapet from x=474..510 (zero color drift!)
    l2_rgb = master.copy()
    l2_nrm = raw_nrm_nearest.copy()
    heal_strip_w = 36
    src_x0 = 474
    for dst_x in range(554, W):
        sx = src_x0 + ((dst_x - 554) % heal_strip_w)
        for y in range(212, 268):
            if l3_right[y, dst_x]:
                l2_rgb[y, dst_x] = master[y, sx]
                l2_nrm[y, dst_x] = raw_nrm_nearest[y, sx]
                l2_mask[y, dst_x] = True

    # Heal L2 completely behind left barrels & glowing brazier (x=70..146, y=252..300)
    # using clean masonry bricks from the matching vertical height on the bridge wall (x=170..246)
    for dst_x in range(70, 146):
        sx = 172 + ((dst_x - 70) % 52)
        for y in range(252, 298):
            if l3_left[y, dst_x]:
                l2_rgb[y, dst_x] = master[y, sx]
                l2_nrm[y, dst_x] = raw_nrm_nearest[y, sx]

    # Exclude L3 near foreground ledges below bridge deck from L2 so no double-extrusion
    l2_mask &= ~(l3_left_ledge & (yy > 294))
    l2_mask &= ~(l3_right_bank & (yy > 266))
    # Keep strictly single connected bridge component (removes any stray pier reflection specks!)
    l2_mask = keep_connected_to_seeds(l2_mask, [(320, 240), (179, 230), (460, 230), (60, 235)])

    # -----------------------------------------------------------------------
    # BUILD MATCHED PIXEL-LOCKED RGBA + NORMAL + EMISSIVE PER LAYER!
    # -----------------------------------------------------------------------
    print("7) Quantizing all 5 layers to shared twilight pixel palette & baking normal/emissive maps...")
    l0_q = quantize_to_palette_nodither(p_l0, pal)
    l1_q = quantize_to_palette_nodither(decontaminate_edge_rgb(p_l1, l1_mask), pal)
    l2_q = quantize_to_palette_nodither(decontaminate_edge_rgb(l2_rgb, l2_mask), pal)
    l3_q = quantize_to_palette_nodither(decontaminate_edge_rgb(master, l3_mask), pal)
    l4_q = quantize_to_palette_nodither(decontaminate_edge_rgb(master, l4_mask, darken=0.80), pal)
    master_q = quantize_to_palette_nodither(master, pal)

    # Layer 0 normal: compute clean mountain slope normals directly from plate_L0 (ZERO ghost clocktower/village!)
    l0_lum = (0.299 * p_l0[..., 0] + 0.587 * p_l0[..., 1] + 0.114 * p_l0[..., 2]) / 255.0
    l0_gx = np.zeros_like(l0_lum)
    l0_gy = np.zeros_like(l0_lum)
    l0_gx[:, 1:-1] = (l0_lum[:, 2:] - l0_lum[:, :-2]) * 2.2
    l0_gy[1:-1, :] = -(l0_lum[2:, :] - l0_lum[:-2, :]) * 2.2
    l0_nrm = np.full((H, W, 3), [128, 128, 255], dtype=np.float32)
    mtn_band = (yy >= 55) & (yy <= 195)
    l0_nrm[mtn_band, 0] = np.clip(128.0 + l0_gx[mtn_band] * 120.0, 40.0, 215.0)
    l0_nrm[mtn_band, 1] = np.clip(142.0 + l0_gy[mtn_band] * 120.0, 60.0, 230.0)
    l0_nrm[mtn_band, 2] = 232.0
    # Copy clean NB3 mountain normals ONLY where 100% unoccluded by L1/L2/L3/L4 & NOT water!
    any_fg_dilated = dilate_mask(l1_mask | l2_mask | l3_mask | l4_mask, 4)
    clean_mtn = mtn_band & (~any_fg_dilated) & (~is_water_norm) & (raw_dep >= 14) & (raw_dep <= 66) & (yy < 176)
    l0_nrm[clean_mtn] = raw_nrm_nearest[clean_mtn]
    l0_nrm[yy > 195] = np.array([128.0, 248.0, 152.0], dtype=np.float32)
    l0_nrm_u8 = normalize_normal_map(l0_nrm)

    # Layer 1 normal: use raw_normal on visible unoccluded village pixels; clean masonry vertical normal behind removed bridge
    l1_nrm = raw_nrm_nearest.copy()
    occluded_by_bridge = l1_mask & (diff_m_l1 > 18.0)
    # Behind bridge on left seawall -> gentle right-facing vertical wall normal (156, 134, 242)
    l1_nrm[occluded_by_bridge & (xx < 320)] = np.array([152.0, 134.0, 242.0])
    # Behind archway/pine on right cliff -> gentle left-facing cliff normal (104, 138, 240)
    l1_nrm[occluded_by_bridge & (xx >= 320)] = np.array([104.0, 138.0, 240.0])
    l1_nrm_u8 = normalize_normal_map(l1_nrm)

    l2_nrm_u8 = normalize_normal_map(l2_nrm)
    l3_nrm_u8 = normalize_normal_map(raw_nrm_nearest)
    l4_nrm_u8 = normalize_normal_map(raw_nrm_nearest)

    layers = [
        ("L0_sky_mountains", l0_q, np.ones((H, W), dtype=bool), l0_nrm_u8, detect_emissive_mask(p_l0, np.ones((H, W), dtype=bool))),
        ("L1_harbor_village", l1_q, l1_mask, l1_nrm_u8, detect_emissive_mask(p_l1, l1_mask)),
        ("L2_stone_bridge", l2_q, l2_mask, l2_nrm_u8, detect_emissive_mask(l2_rgb, l2_mask)),
        ("L3_near_props", l3_q, l3_mask, l3_nrm_u8, detect_emissive_mask(master, l3_mask)),
        ("L4_fg_branches", l4_q, l4_mask, l4_nrm_u8, np.zeros((H, W), dtype=np.uint8)),
    ]

    rgba_layers = {}
    for name, rgb_u8, mask, nrm_u8, emi_u8 in layers:
        rgba = np.dstack([rgb_u8, (mask.astype(np.uint8)) * 255])
        rgba[~mask, :3] = 0
        rgba_layers[name] = rgba
        Image.fromarray(rgba, "RGBA").save(BAKED / f"{name}.png")

        nrm_rgba = np.dstack([nrm_u8, (mask.astype(np.uint8)) * 255])
        nrm_rgba[~mask, :3] = [128, 128, 255]
        Image.fromarray(nrm_rgba, "RGBA").save(BAKED / f"{name}_normal.png")

        Image.fromarray(emi_u8, "L").save(BAKED / f"{name}_emissive.png")

    Image.fromarray(master_q, "RGB").save(BAKED / "master_pixel_locked.png")

    # -----------------------------------------------------------------------
    # Reassemble check: composite L0 -> L1 -> L2 -> L3 -> L4 and verify parity!
    # -----------------------------------------------------------------------
    comp = rgba_layers["L0_sky_mountains"][..., :3].astype(np.float32)
    for name in ["L1_harbor_village", "L2_stone_bridge", "L3_near_props", "L4_fg_branches"]:
        lay = rgba_layers[name]
        a = lay[..., 3:4].astype(np.float32) / 255.0
        comp = lay[..., :3].astype(np.float32) * a + comp * (1.0 - a)
    comp_u8 = np.clip(comp, 0, 255).astype(np.uint8)
    Image.fromarray(comp_u8, "RGB").save(BAKED / "reassembled_check.png")

    # Extract hero sprites
    print("8) Extracting 4-frame Lantern Traveler sprite sheet...")
    hero_meta = extract_hero_sprites()

    # Copy all baked assets into godot_project/assets/
    for p in BAKED.glob("*.png"):
        shutil.copy2(p, GODOT_ASSETS / p.name)

    meta = {
        "native_size": [W, H],
        "palette_colors": int(pal.shape[0]),
        "bridge_walk_y_px": 237,
        "bridge_lanterns_px": [[179, 171], [319, 171], [460, 171]],
        "brazier_px": [124, 274],
        "moon_px": [416, 51],
        "archway_walk_x_px": [526, 566],
        "hero": hero_meta,
    }
    (BAKED / "scene_manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    shutil.copy2(BAKED / "scene_manifest.json", GODOT_ASSETS / "scene_manifest.json")

    # -----------------------------------------------------------------------
    # Build Visual QA Contact Sheets so we inspect EVERY single cutout by eye!
    # -----------------------------------------------------------------------
    print("9) Rendering QA contact sheets...")
    tw, th = 640, 360
    sheet1 = Image.new("RGB", (tw * 3, th * 3), (12, 16, 28))
    dr = ImageDraw.Draw(sheet1)
    tiles = [
        ("MASTER PIXEL-LOCKED", Image.fromarray(master_q, "RGB")),
        ("REASSEMBLED L0..L4", Image.fromarray(comp_u8, "RGB")),
        ("L0 SKY & MOUNTAINS", Image.fromarray(rgba_layers["L0_sky_mountains"][..., :3], "RGB")),
        ("L1 HARBOR VILLAGE (CHK)", composite_on_checker(rgba_layers["L1_harbor_village"])),
        ("L2 STONE BRIDGE (CHK)", composite_on_checker(rgba_layers["L2_stone_bridge"])),
        ("L3 NEAR PROPS + ARCH (CHK)", composite_on_checker(rgba_layers["L3_near_props"])),
        ("L4 FG BRANCHES (CHK)", composite_on_checker(rgba_layers["L4_fg_branches"])),
        ("PIXEL 3D NORMAL MAP", Image.fromarray(pix_nrm_full, "RGB")),
        ("BILATERAL SMOOTH DEPTH", Image.fromarray(np.clip(smooth_dep, 0, 255).astype(np.uint8), "L").convert("RGB")),
    ]
    for idx, (label, im) in enumerate(tiles):
        r_i, c_i = divmod(idx, 3)
        sheet1.paste(im, (c_i * tw, r_i * th))
        dr.rectangle([c_i * tw + 8, r_i * th + 8, c_i * tw + 310, r_i * th + 34], fill=(10, 14, 26))
        dr.text((c_i * tw + 16, r_i * th + 14), label, fill=(100, 235, 255))
    sheet1.save(QA / "qa_layers_overview.png")

    # Hero 4x QA sheet on magenta/cyan checker
    hc = Image.open(BAKED / "hero_walk_sheet.png").convert("RGBA")
    hn = Image.open(BAKED / "hero_normal_sheet.png").convert("RGBA")
    he = Image.open(BAKED / "hero_emissive_sheet.png").convert("RGBA")
    hc_chk = composite_on_checker(np.asarray(hc)).resize((64 * 4 * 4, 64 * 4), Image.Resampling.NEAREST)
    hn_vis = hn.convert("RGB").resize((64 * 4 * 4, 64 * 4), Image.Resampling.NEAREST)
    he_vis = he.convert("RGB").resize((64 * 4 * 4, 64 * 4), Image.Resampling.NEAREST)
    hqa = Image.new("RGB", (64 * 4 * 4, 64 * 4 * 3), (14, 18, 30))
    hqa.paste(hc_chk, (0, 0))
    hqa.paste(hn_vis, (0, 256))
    hqa.paste(he_vis, (0, 512))
    hqa.save(QA / "qa_hero_4x.png")

    # Print coverage stats
    for name, _, mask, _, _ in layers:
        print(f"  {name:20s}: opaque={mask.mean()*100:5.2f}%")
    print("DONE! Inspect frames/qa/qa_layers_overview.png and frames/qa/qa_hero_4x.png!")


if __name__ == "__main__":
    main()
