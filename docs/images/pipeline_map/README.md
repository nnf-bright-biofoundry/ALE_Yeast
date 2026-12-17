# The pipeline map

The map in the main [`README.md`](../../../README.md) shows the default recipe in a simplified form. It is drawn
with [nf-metro](https://seqeralabs.github.io/nf-metro/latest/) (MIT licence) from one text file.

| File | What |
|---|---|
| `yamp_metro.mmd` | The source. Edit this one |
| `yamp_metro_light.png`, `yamp_metro_dark.png` | The images, for GitHub's light and dark mode |

The map is not made from the code. When a step of the default recipe is added, removed or renamed, change the
source and draw both images again. It shows the recipe of `v1.3.0`.

## Draw it again

```bash
python -m venv /tmp/nf-metro && /tmp/nf-metro/bin/pip install nf-metro==3.3.0

cd docs/images/pipeline_map
/tmp/nf-metro/bin/nf-metro render yamp_metro.mmd --mode light -o yamp_metro_light.png
/tmp/nf-metro/bin/nf-metro render yamp_metro.mmd --mode dark  -o yamp_metro_dark.png
```

## What breaks the layout in nf-metro 3.3.0

- `%%metro off_track:` on an output icon: the drawing stops with an error.
- A line from one section to a section two columns away, in a grid of two rows: stops with "defective bundle
  curves" or "exit-turn plan". Keep such a link inside one section, or leave it out.
- A line under a section that is taller than its neighbours cuts through the next box: raise
  `%%metro section_y_gap:`.
- Larger fonts make the map wider, not taller. To change its shape, change the grid
  (`%%metro grid: <section> | <column>,<row>`), then `x_spacing`.
- Section numbers follow the grid, not the flow. Set them with `%%metro number:` inside each section.
- For PowerPoint use a PNG with a transparent background (`--bare --mode light --theme transparent
  --raster-width 3300`), not the SVG: PowerPoint does not read its colours.
