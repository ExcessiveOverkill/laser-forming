# Usage

1. [Laser Forming CAM app](#laser-forming-cam-app)
2. [Bend calculator](#bend-calculator)
3. [Bend analyzer](#bend-analyzer)
4. [Plots](#plots)
5. [Running the job on the machine](#running-the-job-on-the-machine)

## Laser Forming CAM app

Start it from `python/`: `python laser_forming_app.py [part.dxf]`, then use the browser page
(see [SETUP.md](SETUP.md) for options). It turns a flat-pattern DXF into a `.chf` file with two layers:

* **Layer 1** (index 0 in the file): the cut outline.
* **Layer 2** (index 1): the laser-forming lines. Every forming pass is its own contour, so the laser makes one
  straight scan per pass.

### Prepare the DXF

Draw the flat pattern in any CAD program (units mm). **Solid lines are cuts, dashed lines are bend lines.** Each
dashed line becomes one bend. Examples are in `dxf files/`. Lines, arcs, circles and polylines (including bulge arcs) are read; splines are not.

### Load a part and set the bends

* Choose a file from `dxf files/` or use **Upload DXF**.
* The drawing shows the cut outline and the bend lines. Click a bend in the list or on the drawing
  (**Zoom to bend** helps).
* Per bend:

| Setting | Meaning |
|---|---|
| Order # / **Make first** / **Make last** / **Pick order on drawing** | the sequence the bends are made in. Plan it so the head never travels over a flap that is already raised |
| Angle | target bend angle, degrees |
| Radius | target inside radius, mm (passed to the calculator) |
| Flange side / **Flip flange side** | which side of the line is the part that moves up |
| Line order | `away` or `toward` the flange: the order of the parallel lines inside a bend |
| Group number | bends with the same number are made together, interleaved: line 1 of every bend, then line 2 of every bend, and so on. This spreads heat and gives cooling time |
| **Split into two bends** | both sides of the line bend up by half the angle (90 degrees becomes 2 x 45), lines run from the outside toward the DXF line. Global options: separate or alternate halves, which half starts |
| Overrides | width, passes, lines, spacing, pass offset: replace what the calculator returned |

Global settings:

| Setting | Default | Meaning |
|---|---|---|
| Extension | 5 mm | each forming line is extended past both ends so the laser is at constant speed while crossing the part |
| Offset X / Y | 100, 100 | where the part's lower-left corner is placed on the machine bed, mm |
| Alternate pass direction | off | every other pass runs the opposite way |
| Precise bend length | off | every line is trimmed to the material: it runs from its middle to the nearest crossing with the outer outline on each side, plus the extension. Holes are ignored |
| Export arcs as segments | off | write arcs as short line segments instead of true arcs |
| Material | `1 mm stainless steel` | free text saved with each measurement |
| Speeds and accelerations (cut, bend, travel) and bend delay | placeholders | used only for the time estimate. Set them to what your machine really does |

The **time estimate** models every cut run, bend pass and laser-off move as a trapezoid speed profile. It ignores
Mlaser's look-ahead, piercing and on/off delays, so calibrate it against a real run.

### Export

**Export .chf** writes `python/lf_exports/<name>.chf` and offers it as a download. Open it in Mlaser (see
[below](#running-the-job-on-the-machine)).

### Projects

* **Save project** writes `python/lf_projects/<name>.lfproj` (JSON, includes the DXF and all settings).
  **Download project** / **Upload project** move projects between computers.
* The `.lfproj` files in the repo are the parts we made: C channel, closed cube, fan, pie cut, rounded hexagon cup.

### Measured results

After running a part, type the measured angle (and a note) into the bend's **Measured result** section and press
**Save measurement** (saving the project does it too). Each record in `python/lf_measurements/measurements.json`
holds the target and measured angle, error, line length, radius, lines, passes, spacing, pass offset, calculator
output, speeds, extension and material. Re-saving the same run updates its record; changing any process setting adds
a new one. **Download CSV / JSON** exports them for analysis.

## Bend calculator

`python/bend_calculator.py` holds our measured data and one function:

```python
passes_for_angle(width_mm, angle_deg, radius=None) -> {"lines": N, "passes": 1, "spacing": 0.01}
```

* Data: two sets of angle-versus-passes measurements for 1 mm stainless steel strips of width 2, 4, 8, 16, 32, 64 mm
  (`measured_baseline_1mm_SS_widths` and `measured_5s_cooldown_1mm_SS_widths`, with and without 5 s cooldown between passes).
* The 5 s data is used for widths up to 8 mm, the baseline data for wider strips, blended in between (log2 width).
  Samples at or above 90 degrees are ignored. Higher angles are extrapolated with a warning.
* Valid range: width 2 to 64 mm, angle above 0 up to 90 degrees. Outside it raises `ValueError`
  (the app clamps the width and warns).
* The app reloads the module whenever the file changes, so you can edit it while the app runs.

To adapt it to another material or machine, replace the two measurement tables with your own
(`{width: {passes: angle_deg}}`), or write a new `passes_for_angle` that follows the contract below.

### Calculator contract

The app calls `passes_for_angle(width, angle, radius=radius)` if the function accepts `radius`, else
`passes_for_angle(width, angle)`. It accepts any of:

* a number: passes per line (1 line, spacing 0)
* `(passes, spacing)` or `(passes, spacing, pass_offset)`
* a dict or object with any of `passes`, `lines` (or `n_lines`), `spacing`, `pass_offset`

`passes` = passes per line, `lines` = number of parallel lines, `spacing` = centre-to-centre distance between lines
(mm), `pass_offset` = sideways shift per pass (mm, away from the flange). Missing values default to 1 line, spacing 0,
pass offset 0.01 mm.

## Bend analyzer

`python/bend_analyzer.py` measures bend angles on flatbed-scanner images of strip coupons that have been bent
(our two example scans, 1200 dpi, baseline and 5 s cooldown, are not in the repo; their results are in
`python/out/*_angles.csv`). It needs the packages in
`requirements.txt`.

```bash
cd python
python bend_analyzer.py "../laser_forming/my coupon scan.tif"                  # one image
python bend_analyzer.py --all                                                  # every .tif in ../laser_forming (put your scans there)
python bend_analyzer.py img.tif --out results --scale 0.5 --bends 8
```

| Option | Meaning |
|---|---|
| `images...` | one or more image paths |
| `--all` | process every `.tif` in `laser_forming/` |
| `--out DIR` | output folder (default `python/out`) |
| `--scale F` | processing downscale, 1 = full 1200 dpi (default 0.25) |
| `--bends N` | bend vertices to fit per strip (default 8) |

How it works: flatten the scanner background, threshold the dark strips, take each connected shape, skeletonise to a
centre line, pick N bend vertices with a dynamic program, fit a line to each straight section, and report the change
in direction at each vertex (signed, 0 = straight). It expects dark strips on the scanner glass,
separated from each other, laid so the bends show as direction changes in the image plane.

Outputs per image in `--out`: `<name>_angles.csv`, `<name>_angles.json`, and `<name>_annotated.png`
(large, so annotated PNGs are not committed).

## Plots

```bash
cd python
python plot_bend_data.py
```

Writes `bend_angle_vs_passes.png`, `bend_angle_vs_width.png`, `bend_angle_heatmaps.png` and
`bend_angle_saturation.png` next to the script from the tables in `bend_calculator.py`. Copies of the originals are in
`docs/img/`.

## Running the job on the machine

This repo does not talk to the machine. You open the exported file in the vendor software:

1. Open `python/lf_exports/<name>.chf` in Mlaser / NexCut.
2. Set the process parameters of **layer 1** (cut) and **layer 2** (forming). Forming needs the beam well out of
   focus (head raised tens of mm), **follow off**, laser-on delay 0, low-pressure air or N2 only (no oxygen).
   Example parameter files: `laser_forming/1mm stainless forming.xml`, `laser_forming/laser parameters/`.
   (These are the layer settings we used, as exported from the vendor software. Load them there, or copy the values.)
3. The `.chf` stores only geometry and the layer index. Power, speed and height always come from the layers loaded
   in the software. Check the processing order after loading: the software may need "run selected layer last" if layer 2 starts
   too early (see [CHF_AUT_FORMAT.md](CHF_AUT_FORMAT.md) section 2.7).
4. Run a short test first and watch it.
