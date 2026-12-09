# Nano Banana 3 -> Playable HD-2D Pixel Scene Pipeline (Godot 4 + WebGL2)

Turn **one single 2D concept image** into a **playable, 60 FPS, dynamically relit HD-2D pixel diorama** (*Octopath Traveler* style) using **Google Nano Banana 3** (`gemini-nano-banana-3`) layer decomposition, camera-space 3D surface normals, and metric depth — combined with **4 deterministic pixel-engineering fixes** and proven Godot 4 environmental shaders for Z-locked mirror water reflections, drifting 3D valley mist, volumetric lantern light cones, moonlight god-rays, and grounded dynamic character shadows.

![Nano Banana 3 to HD-2D Pipeline Preview](preview.jpg)

## Quickstart: Convert YOUR OWN 2D Concept Image (3 Steps)

Yes — you can feed **your own single 2D concept image** directly into the universal CLI (`scripts/convert_any_2d_to_hd2d.py`, zero hardcoded paths or coordinates) to generate both an offline playable WebGL2 preview and a Godot 4 scene:

1. **Install Python dependencies** (`Pillow` + `NumPy` only, zero heavy ML packages):
   ```bash
   pip install -r requirements.txt
   ```
2. **(Recommended for best 3D parallax & brick relighting)** Generate 0px-aligned **3D Surface Normals**, **Monocular Depth**, and optional **Inpainted Background Plates** from your 2D image using the copy-paste Nano Banana 3 prompts in [`prompts/NB3_PROMPTS.md`](prompts/NB3_PROMPTS.md).
3. **Run ONE command**:
   ```bash
   # Full Nano Banana 3 quality (recommended):
   python3 scripts/convert_any_2d_to_hd2d.py \
     --image my_scene.png \
     --depth my_depth.png \
     --normal my_normal.png \
     --l0-plate my_l0_inpainted.png \
     --walk-y 0.72 \
     --out output/my_scene \
     --install-godot

   # Or test immediately with ONLY 1 single 2D image (sky-flood L0 + intact midground L2 + corner framing, zero roof/wall shear!):
   python3 scripts/convert_any_2d_to_hd2d.py \
     --image my_scene.png \
     --walk-y 0.72 \
     --out output/my_scene
   ```
   - **Single-image mode (`--image` only)** keeps all midground buildings/roofs/trees united on one Z-plane (`L2`, zero wall/roof detachment) while separating sky (`L0`) and corner framing (`L3`/`L4`). Pass **Nano Banana 3 `--depth` + `--normal` + `--l0-plate`** for full 5-plane per-building 3D parallax and crisp brick/roof normal relighting.
   - Double-click `output/my_scene/preview_webgl2.html` to play and orbit **your own** 2D scene in 3D immediately!
   - Inspect `output/my_scene/qa_layers_overview.png` and auto-detected lights/walk height in `output/my_scene/scene_config.json`.
   - If you passed `--install-godot`, open `godot_project/project.godot` in Godot 4.3+ and run `main.tscn` (`--restore-demo` restores the flagship Twilight Lantern Bridge scene anytime).

## What This Pipeline Solves (Observed Pitfalls -> Deterministic Fixes)

1. **Pitfall #1 — Naive Single-Mesh Depth Displacement (`Flying Pixels` + Brick Pits)**
   - Raw AI metric depth maps retain dark brick ink seams and steep foreground-to-sky depth cliffs. Displacing a single 3D mesh stretches overhanging pine boughs and street lanterns into jagged curtains.
   - **Fix #1**: Decompose into **5 frustum-matched discrete Z-planes** backed by Nano Banana 3 inpainted plates (`L0` Sky/Fjord, `L1` Harbor Village, `L2` Stone Bridge + 3 Lanterns, `L3` Walk-Through Archway Front & Props, `L4` Overhanging Corner Pines) + apply `3x3` morphological closing & bilateral filtering to the depth map for clean atmospheric haze and tilt-shift DoF.
2. **Pitfall #2 — Raw AI Smooth Normal Maps (`Greasy Plastic`)**
   - Linear-filtered AI normal maps with continuous Blinn-Phong speculars melt crisp pixel art into washed-out gray clay, while uncapped additive lights blow character faces out to flat white.
   - **Fix #2**: Nearest-downsample normals to the native `640x360` pixel grid (exact `3x` integer upscale to 1080p), renormalize unit vectors, disable MSAA/mipmaps, quantize dynamic lantern + moonlight `dot(N, L)` into **3 crisp arcade steps (`0.12 / 0.56 / 1.00`)** with a highlight-preserving filmic shoulder, and protect glowing windows, lanterns, brazier flames, and crescent moon on a dedicated emissive mask.
3. **Pitfall #3 — Godot 4 `ALPHA = 1.0` Transparent-Queue Z-Sort Trap**
   - Writing `ALPHA = 1.0` in a Godot 4 spatial cutout shader silently moves the mesh into the transparent render queue sorted by mesh-origin distance to camera — causing a walking character on a bridge plane (`z=+0.28`) to suddenly render **behind** the bridge parapet (`z=0.0`) as soon as they step off-center!
   - **Fix #3**: Keep all cutout cards (`L0`–`L4` + `Hero`) strictly in the **opaque hardware depth-buffer queue** (`if (alb.a < 0.5) discard;` with `depth_draw_opaque`, zero `ALPHA` assignment), paired with a shared 96-color zero-dither palette and 1px edge decontamination.
4. **Atmospheric HD-2D Living World Shaders (Adapted from Proven Godot 4 Recipes)**
   - **Grounded Contact & Dynamic Street-Lantern Cast Shadow** (`hd2d_layer.gdshader`): Post-lighting boot contact shadow + directional cast shadow swinging dynamically away from the nearest street lantern across the cobblestone deck.
   - **Octopath-Grade Anti-Crawl Sharp-Bilinear 1080p Rendering** (`hd2d_layer.gdshader` + `hd2d_hero.gdshader`): Native 1080p SubViewport with alpha-weighted Sharp-Bilinear texel filtering (`fwidth` 1-screen-pixel border AA) keeps pixel blocks 100% razor-sharp while eliminating rotating staircase Moiré/pixel-crawling on bridge edges and brick walls, paired with subtle non-periodic multi-frequency organic brazier warmth.
   - **Z-Locked Mirror Water Reflections** (`hd2d_water_refl.gdshader`, adapted from `puddle_reflection` + GDQuest `water_2D`): Dual-scrolling seamless periodic FBM noise (`noise_tile_256.png`) warping inverted reflections flush against the curved quay/cliff waterline (`z=-2.16`) and the stone bridge arches, street lanterns, brazier flame, and live walking hero (`z=-0.06`), seamlessly blended across the distant fjord horizon — zero zebra stripes, zero horizon step, zero parallax drift.
   - **3D Drifting Alpine Valley Mist** (`hd2d_mist.gdshader`, adapted from GDQuest `clouds2D`): Two domain-warped volumetric fog curtains sandwiched between `L0`/`L1` (`z=-3.7`) and `L1`/`L2` (`z=-1.1`).
   - **Volumetric Street-Lantern Cones & Slanted Moonlight God-Rays** (`hd2d_lantern_cones.gdshader` + `hd2d_post.gdshader`, adapted from `volumetric_light_shaft`): Silky airborne golden light cones beneath every bridge lamp (zero UV-space Bayer Moiré), multi-ribbon slanted moonbeams from the crescent moon, 24 crisp `640x360` floating pixel fireflies & sparks, and top/bottom-only tilt-shift DoF.

## Interactive WebGL2 Browser Lab (`index.html` / `demo/index.html`)

Open **[Live Interactive WebGL2 Lab](https://dominonotesexpert.github.io/hd2d-nano-banana-3-pipeline/)** (or double-click `index.html` locally — zero build, zero CDN, runs offline):
- **3D Z-Axis Layer Explode** slider & animated demo button with holographic layer frames
- **Draggable Split-Screen Laser Compare** against **Pitfall #1 (Raw Depth Mesh)**, **Pitfall #2 (Smooth Plastic)**, **Flat 2D Original**, **NB3 3D Normals**, and **Smoothed Depth**
- **Playable Lantern Traveler** (`A` / `D` or Auto-Patrol) with grounded dynamic cast shadow walking **through** the mossy stone archway (`L2` back pillar behind hero, `L3` front pillar & pine in front) while reflecting live in the canal below
- **Drag Canvas** for real-time 3D camera orbit, or hold **`Shift` + Move Mouse** to wave the golden lantern light dynamically across every brick normal

## Godot 4.7 Project Controls (`godot_project/`)

Open `godot_project/project.godot` in Godot 4.3+ (verified on Godot 4.7.2 `gl_compatibility` / OpenGL 4.1) and run `main.tscn`:
- `A` / `D` or `Left` / `Right`: Walk the Lantern Traveler across the cobblestone bridge
- `Space`: Toggle Auto-Patrol
- `E`: Smooth 3D Z-Axis Layer Explode
- `Mouse Drag`: Orbit 3D Camera
- `1`–`6`: Live switch between Final HD-2D, Pitfall #1 Raw Depth Mesh, Pitfall #2 Smooth Plastic, Flat 2D, NB3 3D Normals X-Ray, and Smoothed Depth X-Ray
- `T`: Toggle Tilt-Shift DoF + Pixel Bloom
- `H`: Toggle HUD

## Repository Layout

- `index.html` / `demo/index.html` — Self-contained offline-ready WebGL2 HD-2D Interactive Lab (~2.66 MB)
- `prompts/NB3_PROMPTS.md` — Copy-paste Nano Banana 3 (`gemini-nano-banana-3`) prompts for 0px-aligned 3D surface normals, monocular depth, background inpainting plates, and 4-frame hero sprite sheets
- `scripts/convert_any_2d_to_hd2d.py` — **Universal 1-command CLI** to convert ANY 2D concept image into 5 Z-planes, 96-color palette lock, pixel-locked normals, smoothed depth, auto-detected `scene_config.json`, Godot 4 assets, and a standalone WebGL2 playable HTML preview
- `scripts/nb3_hd2d_bake.py` — Flagship Twilight Lantern Bridge deterministic baker
- `scripts/build_web_lab.py` — Standalone HTML5/WebGL2 bundler
- `godot_project/` — Complete Godot 4 project (`main.tscn`, `main.gd` with automatic `scene_config.json` custom scene support, `capture_hd2d_gpu.gd`, all 7 `.gdshader` files, seamless `noise_tile_256.png`, and flagship Twilight Lantern Bridge `640x360` assets)
- `requirements.txt` — Minimal Python dependencies (`pillow`, `numpy`)
- `preview.jpg` — 1920x1080 Z-Explode vs Live HD-2D preview
