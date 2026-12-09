# Nano Banana 3 (`gemini-nano-banana-3`) Production Prompt Recipes

Use these exact verified prompt patterns to turn **any single 2D concept image** into pixel-aligned (`0px` drift) inputs for `scripts/convert_any_2d_to_hd2d.py`.

> **Tip for 0px alignment**: Always attach your master 16:9 `concept.png` as the reference image when running Prompts 2, 3, and 4, and keep the exact 16:9 aspect ratio.

---

## Prompt 1 (Optional) — Master 16:9 HD-2D Concept Image

If you don't already have a 2D concept illustration, generate one with clear horizontal depth planes and an unobstructed walkable middle band:

```text
High-density 32-bit modern HD-2D pixel-art / detailed 2D fantasy game environment in crisp 16:9 composition (Octopath Traveler aesthetic), [DESCRIBE YOUR SCENE: e.g., autumn lantern-lit mountain shrine stone path overlooking a misty valley at dusk].

Strict layered 2.5D composition:
- Far background (top 45%): sky, sun or moon, distant peaks, atmospheric haze.
- Mid-far background: village silhouettes, distant shrine roofs, trees, or cliffside structures.
- Midground hero walkway (horizontal band across lower-middle, y ≈ 60%–72%): clean, continuous walkable cobblestone path / wooden bridge / stone terrace running left-to-right across the entire frame, completely EMPTY of characters so a playable sprite can walk across it.
- Foreground depth accents (far left & far right edges only): framing pillars, archway, lanterns, barrels, or overhanging tree branches in the top corners.

Crisp dark pixel-art silhouettes, dramatic warm-vs-cool twilight lighting, NO text, NO UI, NO characters.
```

---

## Prompt 2 (Recommended) — 0px-Aligned Camera-Space 3D Surface Normal Map

Attach your `concept.png` as reference and run:

```text
Convert the reference image directly into a 100% pixel-aligned Camera-Space 3D Surface Normal Map (standard XYZ-to-RGB normal map encoding). Maintain exact 1:1 pixel alignment, exact 16:9 framing, and identical silhouettes and positions of every single architectural element, stone, building, tree, terrain, and prop from the reference image without cropping, shifting, zooming, or redrawing anything in a different spot.

Output ONLY a pure matte RGB 3D surface normal map with NO original albedo colors, NO lighting, NO lantern glow, NO firelight, NO shadows, NO dark ink outlines, and NO text:
- Standard XYZ-to-RGB camera-space normal encoding: Red = X (-1 left = 0, 0 = 128, +1 right = 255), Green = Y (-1 down = 0, 0 = 128, +1 up = 255), Blue = Z facing the camera (+1 = 255).
- Sky and far horizon background: completely flat uniform neutral lavender-blue (#8080FF, RGB 128,128,255) with NO sun/moon glow or clouds.
- Horizontal upward-facing planes (walkable ground, stone caps, stair treads, calm water): bright green-cyan (#80E8A0 to #80FFA8) with crisp bevels along individual stone edges.
- Front camera-facing vertical walls: neutral lavender-blue (#8080FF) modulated by fine local masonry/wood relief.
- Left-facing angled planes (left roof slopes, left bevels, left pillar faces): cool blue-violet (#4080F0 to #60A0FF).
- Right-facing angled planes (right roof slopes, right bevels, right pillar faces): warm magenta-pink (#E080F0 to #FF90D8).
- Sculpt crisp fine micro-geometry normals across bricks, roof shingles, wooden beams, cylindrical posts/barrels, angular rocks, and rounded volumetric foliage clusters.
```

---

## Prompt 3 (Recommended) — 0px-Aligned Monocular Metric Depth Map

Attach your `concept.png` as reference and run:

```text
Convert this exact reference image into a 100% pixel-aligned monocular metric depth map in pure grayscale, maintaining exact 1:1 alignment, 16:9 framing, and identical object silhouettes with zero shifting, zooming, cropping, or movement of any element.

Remove ALL original colors, lighting, glow, reflections, shadows, and thin surface ink lines (no brick mortar lines, no cobblestone cracks, no roof shingle lines, no window frames):
- Pure black (#000000) to very dark gray (#181818): sky, clouds, moon/sun, and furthest horizon mountains.
- Dark-to-mid gray (#383838 to #707070): distant buildings, hills, and mid-far background structures.
- Mid-bright gray (#989898 to #C8C8C8): main midground walkable path, bridge, ground plane, and midground walls/lamps.
- Bright gray to pure white (#DCDCDC to #FFFFFF): closest foreground props, archways, pillars, embankments, and overhanging top-corner tree branches.
- Keep every object's depth smooth and flat across its interior surface, with crisp clean depth jumps ONLY at true object silhouettes. No text, no borders.
```

---

## Prompt 4 (Optional, Best 3D Parallax) — Inpainted Background Plate (`L0` / `L1`)

For wide 3D camera orbits with zero edge stretching behind foreground structures, attach `concept.png` and generate a clean background plate:

```text
Edit the reference image to create a clean inpainted background plate by removing ONLY the foreground elements ([LIST FOREGROUND ELEMENTS: e.g., overhanging corner branches, foreground stone bridge, lanterns, archway, barrels, near props]) and seamlessly inpainting the hidden background behind them.

STRICT RULES:
- Keep ALL remaining background elements (sky, mountains, distant horizon, [KEEP MIDGROUND IF MAKING L1]) 100% pixel-aligned in their exact original positions with ZERO drift, zoom, or crop.
- Match the exact art style, palette, and pixel/brush detail of the reference image.
- Fill removed areas naturally with continuous background scenery (misty hills, calm water, sky, or extended walls/ground). No characters, no foreground props, no text.
```

---

## Prompt 5 (Optional) — 4-Frame Playable Character Walk Cycle Sheet

To replace the default Lantern Traveler sprite with your own character (`--hero-sheet`):

```text
A 16:9 horizontal 2D pixel-art RPG character sprite sheet of [DESCRIBE YOUR CHARACTER: e.g., a hooded forest ranger carrying a glowing emerald lantern] for an Octopath Traveler HD-2D style game, set on a completely solid uniform flat pure bright magenta (#FF00FF) background.

Exactly 4 evenly spaced side-view walk-cycle animation frames facing RIGHT arranged side by side in ONE single horizontal row across the center, with generous empty magenta space separating all 4 sprites so none touch. All 4 sprites are identical in scale and height (~2.2 heads tall chibi-heroic RPG proportions), crisp pixel art with dark outlines, ZERO drop shadow on the magenta background, ZERO ground line, ZERO text, ZERO grid boxes.
```

---

## Run the Universal Converter (One Command)

```bash
# Minimal (only 1 single 2D image — automatic heuristic depth + Sobel normals):
python3 scripts/convert_any_2d_to_hd2d.py \
  --image my_scene.png \
  --out output/my_scene

# Full Nano Banana 3 quality (recommended):
python3 scripts/convert_any_2d_to_hd2d.py \
  --image my_scene.png \
  --depth my_depth.png \
  --normal my_normal.png \
  --l0-plate my_l0_inpainted.png \
  --out output/my_scene \
  --install-godot
```

- Double-click `output/my_scene/preview_webgl2.html` to play and inspect your scene immediately in any browser!
- Or open `godot_project/project.godot` in Godot 4.3+ and run `main.tscn` (`--restore-demo` restores the default Twilight Lantern Bridge assets anytime).
