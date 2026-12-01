# NexCut / Mlaser `.chf` and `.aut` file formats

Reference for generating laser job files outside the vendor software.
Derived on 2026-10-11 from files saved by Mlaser v0.0.1.51 Beta (format version 9), by saving one change at a time
and diffing. Sample files are in `example files/`; two hand-generated files are in `example files/generated/`.

Confidence marks used below:

- **[C]** confirmed by a controlled diff or a load test in the software
- **[I]** inferred from the data, not separately tested
- **[?]** unknown

## 1. Overview

| File | Contains | Use |
|---|---|---|
| `.chf` | Geometry, processing order, layer index per contour, per-contour options (leads, micro-joints, cool points, gap) | Drawing only. Process settings come from whatever layers are loaded in the software. |
| `.aut` | The `.chf` content verbatim, then all 11 layers' process parameters, then small trailer sections | Self-contained job. The target for generated forming jobs. |

Key facts:

- Both are text. `.chf` is ASCII; `.aut` is UTF-8 (layer names may contain Chinese). Line endings are CRLF. **[C]**
- One value per line. Points are `x,y` on one line. Numbers are written with 6 decimals; zero is often written `0.0`. **[C]**
- Units are mm; angles are degrees in the lead block and radians in arc segments. **[C]**
- Coordinates are relative to the reference (dock) point selected when saving. Changing the reference only shifts
  every coordinate; no other field changes. **[C]**
- The magic string is `scFlie` (sic). The last line is `eof`. **[C]**
- A `.chf` carries no power, speed, height or gas. It only names a layer index. **[C]**
- Hand-generated `.chf` files load correctly in the software. **[C]** A hand-generated `.aut` has not been tested yet.

## 2. `.chf` structure

```
scFlie
9                               format version (bundled vendor samples use 4 and 5, with a looser layout)
<Begin Graphs>
N                               number of contours ("graphs")
  ... N contour blocks ...
<End Graphs>
<Begin Vision>
0
<End Vision>
0                               footer, identical in every sample [?]
0.0
0.000000,0.000000
0.000000,0.000000
eof
```

**File order is processing order. [C]** The two "3 lines" samples differ only in which contour block comes first.

Identical overlapping contours are kept as separate blocks (5 stacked lines are saved as 5 contours), so multiple
passes can be expressed by repeating a contour. **[C]** at file level; behaviour when run is untested.

### 2.1 Contour block

```
####graph NO:k                  1-based index
8                               constant in every sample [?]
0.010000                        tolerance (0.100000 in the old vendor samples) [I]
<Glyphs>
length                          total path length, mm
xmin,ymin                       bounding box
xmax,ymax
xstart,ystart                   where processing starts
xend,yend                       where processing ends (same as start for closed shapes)
M                               number of segments ("glyphs")
  ... M segment blocks ...
junk                            integer; varies with no pattern (6553645, 3211298, 1078402444, ...). Write 0. [C: 0 loads]
0                               [?]
<Vision Feature>
0
<End Vision Feature>
<End Glyphs>
layer                           0-based layer index, see 2.3
1                               [?] 1 in all drawn samples; 2 on the closed contours of the DXF-imported logo
<Crafts>
  ... per-contour options, see 2.4 ...
<End Crafts>
```

Load-test result: a file with a deliberately wrong `length` and bounding box still loads and draws correctly. The
bounding box appears to be used only for the initial view zoom. Write correct values anyway. **[C]**

Reversing a contour's direction swaps `xstart,ystart` with `xend,yend` and sets each segment's direction flag to
`-1`. The segment geometry itself is not rewritten. **[C]** for line and arc.

### 2.2 Segment blocks

Every segment starts with:

```
####Gly: j                      1-based index
dir                             1 = as stored, -1 = traversed in reverse
type                            2, 3, 4, 6 or 7
```

followed by type-specific data:

| Type | Shape | Data lines |
|---|---|---|
| 2 | Line | `x1,y1` / `x2,y2` / `0` (trailing value unknown **[?]**) |
| 3 | Arc | `cx,cy` / `radius` / `startAngle` / `endAngle` |
| 4 | Full circle | `cx,cy` / `radius` |
| 6 | Polyline | `closed` (0 or 1) / `n` / then n pairs of `x,y` and `bulge` |
| 7 | Spline | `a` / `b` / `nCtrl` / nCtrl control points / `nKnots` / nKnots knot values |

Notes per type:

- **Arc (3).** Angles are radians. The arc is always stored counter-clockwise from `startAngle` to `endAngle`. A
  clockwise cut is the same data with `dir = -1` and the contour start/end swapped. **[C]** (`arc fwd` / `arc rev`)
  Check: start point = `(cx + r·cos(startAngle), cy + r·sin(startAngle))`.
- **Circle (4).** Start point is at angle 0 (`cx + r, cy`). **[I]** from two samples.
- **Polyline (6).** A rectangle or polygon drawn in the software is one closed polyline, not separate lines. **[C]**
  `bulge` belongs to the edge leaving that vertex: 0 is straight, otherwise `tan(sweep/4)`; `-0.414214` is a 90°
  clockwise corner arc. **[I]** from the vendor rounded-rectangle sample.
- **Spline (7).** Cubic: `nKnots = nCtrl + 4`. **[I]** Knots are either normalised 0..1 or in length units. The two
  header fields are not understood: an open curve has `0` / `3`, the ellipse has a junk-looking value / `1`. **[?]**
  An ellipse drawn in the software is saved as a 16-point spline (four Bézier quarters).

### 2.3 Layer index

The line immediately after `<End Glyphs>`. **[C]**

| Value | Layer in the UI |
|---|---|
| 0 | Layer 1 |
| 1 | Layer 2 |
| 2 | Layer 3 |
| ... | ... |
| 10 | The "bk" layer |

In a `.aut`, layer index `i` corresponds to `<PLayerParam(i+1)>`. **[I]**

### 2.4 `<Crafts>` block (per-contour options)

```
<Crafts>
-1                              [?]
0.0                             [?]
<PWM Control>
1                               [?]
nMicro                          number of micro-joints
  pos                           per joint: centre position (fraction of path length)
  lengthMm                      per joint: joint length in mm
nBreak                          0 when there are no joints; 2 with one joint
  frac ...                      nBreak positions (fractions): start and end of each joint
<End PWM Control>
startPos                        start-point position as a fraction of path length; 0.0 = default
gap                             gap/seal value in mm (1.000000 for a 1 mm gap seal); overcut encoding untested [?]
<GuideCurve Para>
inType                          lead-in: 0 none, 1 line, 2 arc, 3 line+arc
inAngle                         degrees
inLength                        mm
inRadius                        mm
side                            0 or 1, see below
outType                         lead-out, same coding
outAngle
outLength
outRadius
<End GuideCurve Para>
<coolPos Para>
nCool                           number of cool points
  pos ...                       one position per cool point (fraction of path length)
<End coolPos Para>
<End Crafts>
```

- All positions along a path are fractions from 0 to 1 of the total path length. **[C]** Example: a 0.5 mm joint on
  a 117.09 mm rectangle is stored as centre `0.164599`, start `0.162464`, end `0.166734`.
- The grouping of the micro-joint lines (count, then position and length, then a second count and boundary list) is
  my reading of a single one-joint sample. **[I]** Save a two-joint file before relying on it.
- `side`: 0 for "inside", 1 for "outside" on a closed shape. It also becomes 1 when an open line or arc is reversed,
  and whenever a start point, lead, micro-joint or cool point was set in the samples. **[C]** values, **[I]** meaning.
- With no leads the software still writes default lead dimensions (`90.000000`, `2.000000`, `1.000000`).
- The sample named `rectangle lead in-out line-arc` is byte-identical to the arc version (type 2); only the 45°
  sample has type 3. The first save probably did not take the setting.

### 2.5 Minimal complete example

One 50 mm line from (10,10) to (60,10) on layer 1, no leads. This is `example files/baseline.chf`, with the junk
value replaced by 0.

```
scFlie
9
<Begin Graphs>
1
####graph NO:1
8
0.010000
<Glyphs>
50.000000
10.000000,10.000000
60.000000,10.000000
10.000000,10.000000
60.000000,10.000000
1
####Gly: 1
1
2
10.000000,10.000000
60.000000,10.000000
0
0
0
<Vision Feature>
0
<End Vision Feature>
<End Glyphs>
0
1
<Crafts>
-1
0.0
<PWM Control>
1
0
0
<End PWM Control>
0.0
0.0
<GuideCurve Para>
0
90.000000
2.000000
1.000000
0
0
90.000000
2.000000
1.000000
<End GuideCurve Para>
<coolPos Para>
0
<End coolPos Para>
<End Crafts>
<End Graphs>
<Begin Vision>
0
<End Vision>
0
0.0
0.000000,0.000000
0.000000,0.000000
eof
```

### 2.6 Group and text graphs, and layer per graph type (from `laser_forming/1mm SS bend process calibration test.chf`, 2026-11-11)

The 94-graph calibration file contains three graph shapes that the example files did not. The header value after
`####graph NO:k` tells them apart. **[C]** for the layouts, **[I]** for the names.

| Header | Shape | Where the layer index is |
|---|---|---|
| `8` | Single contour, as in 2.1 | The line after the last `<End Glyphs>` (section 2.3). The line after it is `1` or `2`. |
| `9` | Group graph (an array or pattern): bbox lines, then N blocks `####Group elem NO:m` (tolerance, `<Glyphs>`...`<End Crafts>`) | The **second-to-last line of the graph**, after the final `<End Crafts>`. The last line is `2`. |
| `10` | Text graph: starts with a coordinate line, `<Text para>` ... `<End Text para>`, then group elements | The second-to-last line of the graph. The last line is `1`. |

- Inside a group element, the line after `<End Glyphs>` is `1` for hdr-9 and equals the layer for hdr-10. Only the
  graph-end line was seen to change with layer, so use that one for hdr 9 and 10. **[C]**
- Group elements are stored as a whole inside one graph, so the app moves, sorts and layers them as one unit.
- Counts seen: group graphs hold 2, 4, 8, 16, 32, 64 or 128 elements.

### 2.7 Processing order is not only the file order (found 2026-11-11)

Earlier finding: file order is processing order (section 2). Newer evidence says there is a second place the order lives.

- Hand-reordering graph blocks (moving layer 6 first, then layer 1, then layer 2, renumbering `####graph NO`) loaded,
  but the user reported the machine still ran layer 2 contours before all of layer 1 had finished. **[C, from the
  user's report]**
- In the app, selecting layer 2 and choosing "run selected layer last" fixed the run order **without changing the
  `.chf`**. After the user saved, the file was identical block for block to the hand-reordered one (same layer
  sequence 6, 1, 2, 7). So that sort is not stored in the `.chf` graph order or numbering. **[C]**
- `Mlaser...\File\ManuContour.dat` is written at the same moment as `Fileutosave.chf` and looks like the real
  order list:
  ```
  scFlie
  86            number of entries
  0             then contour indices, 0-based, one per line
  9
  10 ... 93
  eof
  ```
  Here 86 of 94 contours are listed: index 0 first, then 9..93 ascending. Indices 1-8 are missing, and those are
  exactly the eight hdr-10 text graphs. **[C]** for the contents, **[I]** that it is the processing-order list and
  that text graphs are left out of it (they may be engraved separately, or skipped).
- A stale copy of the same file sits in `File\Temp\ManuContour.dat` (22 bytes, 2025). `tempGraph.chf` and
  `tempIsBreak.ini` live there too, which fits a resume-after-break feature. **[I]**
- Working theory: the app keeps its own order list and applies it at run time. Loading a `.chf` does not
  necessarily reset it, so reordering blocks in a file can lose to a previous or app-side sort. **[?]**
- To make an order stick, use the in-app sort (for example "run selected layer last") and save, then inspect
  `ManuContour.dat`. Not tested: whether editing `ManuContour.dat` directly changes the run order.

Open items: confirm that the numbers in `ManuContour.dat` index the file's graph order, and whether the app rebuilds
the list from layer numbers when "sort by layer" is on. A simple test is a 3-line file with layers 1-2-3, run the
app sort, and diff `ManuContour.dat` before and after.

## 3. `.aut` structure

A `.aut` is five parts concatenated. Note that the section markers are glued directly to the neighbouring text
with no line break where shown. **[C]**

```
<entire .chf content, byte for byte, ending "eof\r\n">
TASK_GRAPH<ParameterRoot>\r\n
<PLayerParam1>\r\n
<GP attr="value" ... />\r\n            164 attributes on one line
</PLayerParam1>\r\n
 ... PLayerParam2 to PLayerParam11 ...
</ParameterRoot>\r\n
TASK_LAYERscFlie\r\n
N+1\r\n                                contour count plus one
0\r\n 1\r\n ... N-1\r\n                one index per contour, in order
0\r\n
eof\r\n
TASK_MANUscFlie\r\n
0\r\n
0\r\n
eof\r\n
TASK_IS_BREAK                          end of file, no trailing newline
```

- The marker placement is odd: `TASK_GRAPH` follows the graph section it names, and `TASK_LAYER` follows the layer
  XML. Reproduce the byte layout exactly rather than reasoning from the names.
- The `TASK_LAYER` list was `0..N-1` in every sample, including the two files with opposite processing order, so it
  is not the order list. Its meaning is unknown. **[?]**
- `TASK_MANU` and `TASK_IS_BREAK` were constant. By name they hold manual-processing state and a resume-after-break
  flag. **[I]**
- Layer parameters live only here. Changing layer 2 power from 100 to 50 changed `PLayerParam2 CutPower` in the
  `.aut` and nothing in the `.chf`. **[C]**

### 3.1 Layer parameters (`<GP .../>`)

Same schema as the layer file exported from the software (`aluminum 3mm 2.0s F0 air layer settings.xml`), which
wraps a single `<PLayerParamN>` in `<ParameterRoot>`. Every layer has all 164 attributes. Meanings below are from
the attribute names and the manual's parameter list; units are **[I]** unless you have checked them in the UI.

Attributes most relevant to forming:

| Attribute | Layer 1 value | Meaning |
|---|---|---|
| `NoFollow` | 0 | Disable height following for this layer. 0 on every layer so far; behaviour untested. |
| `AdvFixHeightCutPos` | 20 | By name, a fixed Z position for fixed-height cutting. Untested. |
| `CutHeight` | 0.5 | Follow height while cutting, mm. |
| `UpHeight` | 15 | Lift height between contours, mm. |
| `ShortDistNoUp` | 1 | Skip the lift on short jumps. |
| `CutSpeed` | 50 | Cutting speed. The UI unit may differ from the stored unit (one layer stores `83.333333333333343`). |
| `CutPower` | 100 | Power, %. |
| `CutFreq` | 1000 | PWM frequency, Hz. |
| `CutPeakCurrent` | 100 | Peak power, %. |
| `CutGasType` | 5 | Gas selection code. Values seen: 0, 1, 5. Mapping unknown. **[?]** |
| `CutAirPressure` | 0.85 | Gas pressure. |
| `CutFocusPos` | 0 | Focus position. |
| `LaserOnDelay`, `LaserOffBeforeDelay`, `LaserOffAfterDelay` | 10, 0, 0 | Laser on/off delays, ms. |
| `PreDrill`, `DrillDelay0`, `DrillPower0`, ... | | Piercing. Levels 0 to 4 each have height, focus, power, frequency, peak, gas, pressure, delay and gradual options. |
| `SlowStart`, `SlowStartLength`, `SlowStartSpeed` | 0, 1, 10 | Slow start of each contour. |
| `PowerAdjustWithSpeed`, `PWMCurveNodes` | 0, `0,0,15,35,...` | Power-versus-speed curve (pairs of speed %, power %). |
| `FreqAdjustWithSpeed`, `FreqCurveNodes` | 0, `0,100,100,100` | Frequency-versus-speed curve. |
| `ManuType` | 2 | Process type code. Values seen: 0, 1, 2. Mapping unknown. **[?]** |
| `NoManu` | 0 | By name, skip processing this layer. |
| `LayerFileName` | `Aluminum 3mm 2.0S F0 air` | Name of the loaded parameter file (display only **[I]**). |

Remaining attribute groups, for completeness:

- Flags: `ShortDistGasKeepOn`, `NoCloseGasInManu`, `WithFilm`, `PreDrillIsNotUp`, `AfterPreDrillMustDrillBeforeCut`,
  `PreLaserOnFactor`, `LeadLineParam_Enable`
- Piercing levels 0 to 4: `DrillHeightN`, `DrillFocusPosN`, `EnableFocusGradualN`, `FocusGradualEndPosN`,
  `FocusGradualTimeN`, `DrillPowerN`, `DrillFreqN`, `DrillPeakCurrentN`, `DrillGasTypeN`, `DrillGasPressureN`,
  `DrillDelayN`, `EnableGradualDrillN`, `GradualTimeN`, `BeforeLaserOffDelayN`, `AfterLaserOffDelayN`
- Bolt pierce 1 to 5: `BoltDrill_Enable_N`, `BoltDrill_Power_N`, `BoltDrill_Freq_N`
- Smooth pierce: `EnableSmoothPierce`, `SmoothPierceDrillHeight`, `SmoothPierceDrillTime_ms`,
  `SmoothPierceDrillFocusPos`, `SmoothPierceDrillPower`, `SmoothPierceDrillFreq`, `SmoothPierceDrillPeakCurrent`
- Residue cleaning: `CleanResidue_Enable`, `_WorkH`, `_WorkV`, `_WorkFocus`, `_GasType`, `_GasP`, `_PeakCurrent`,
  `_Power`, `_Freq`, `_WorkR`, `_SpiralTimes`
- Ramp up/down at contour ends: `UD_UpEnable`, `UD_UpLen`, `UD_UpSpeed`, `UD_UpAdvEnable`, `UD_UpDuty`, `UD_UpFreq`,
  and the matching `UD_Down...` set
- Follower vibration suppression: `ZFVibAbat_Level`, `ZFVibAbat_Level_Thick`, `ZFVibAbat_Coef`, `ZFVibAbatType`
- Contour shift: `EnableContourShift`, `ContourShiftXDist`, `ContourShiftYDist`
- Curve smoothing: `PowerCurveSmoothType`, `FreqCurveSmoothType`
- Other: `Note`, `RecentFile`

## 4. Rules for generating files

1. Write CRLF line endings, 6-decimal numbers, and points as `x,y` with no spaces.
2. Emit contours in the order they should run.
3. Compute `length`, the bounding box, and the start/end points correctly, even though the loader tolerates errors.
4. Write `0` for the junk integer.
5. Copy every line marked **[?]** exactly as in the baseline example.
6. Set the layer line to the 0-based layer index.
7. For a reversed line or arc, keep the geometry, set `dir` to `-1`, and swap the contour's start and end points.
   Arc geometry is always counter-clockwise.
8. For a `.aut`, start from a `.aut` saved by the software: keep its `TASK_GRAPH` layer XML and trailers, replace the
   `.chf` part, and rewrite the `TASK_LAYER` list for the new contour count. Edit only the layer attributes you mean
   to change.

`example files/generated/gen A - 3 lines layers 1-2-3.chf` was produced by these rules and loads with the right
layers.

## 5. Open questions

| Question | How to answer it |
|---|---|
| Does a hand-built `.aut` load, and do its layer values replace the ones in the software? | Generate one with an obvious change (for example layer 1 `CutSpeed`) and load it. |
| Which attributes change for follow-off / fixed-height processing? | Save a `.aut` with one layer configured that way and diff against `baseline.aut`. |
| `ManuType` and `CutGasType` code tables | Save one `.aut` per process type and per gas choice. |
| Micro-joint line grouping | Save a rectangle with two joints. |
| Overcut versus gap encoding in the `gap` line | Save a rectangle with overcut. |
| Kerf compensation | Not tested at all; it may rewrite geometry or add a field. |
| The `1` / `2` line after the layer index | Compare a DXF-imported closed shape with the same shape drawn in the software. |
| Spline header fields | Save a closed spline and a spline with a different point count. |
| The constants `8`, `-1`, `0.0`, `1` and the footer | No sample has varied them yet. |
| `TASK_LAYER` list meaning | Unknown; it tracked only the contour count. |

## 6. Sample file index

All in `example files/`, each with a `.chf` and (except where noted) a `.aut`.

| File | What it isolates |
|---|---|
| `baseline` | One line, layer 1 |
| `baseline layer 2`, `layer 3`, `layer bk` (`.chf` only) | Layer index |
| `baseline reversed direction` | Direction flag on a line |
| `baseline stacked` | Five identical lines |
| `2 lines 2 layers` | Two layers; layer 2 power changed to 50 from here on |
| `3 lines bottom to top order`, `top to bottom order` | Processing order |
| `rectangle` | Closed polyline |
| `rectangle lead in-out line`, `arc`, `line-arc`, `line-arc 45deg` | Lead types and dimensions |
| `rectangle inside`, `outside` | Side flag |
| `rectangle path-start` | Start-point position |
| `rectangle microjoint`, `cool point`, `gap seal 1mm` | Per-contour options |
| `rectangle bottom-left homeref`, `top-left homeref`, `right homeref` | Reference point |
| `circle`, `3pt arc`, `scan arc`, `polygon`, `elipse`, `curve`, `long curve` | Segment types |
| `arc fwd`, `arc rev` (`.chf` only) | Direction flag on an arc |
| `generated/gen A - 3 lines layers 1-2-3.chf` | Hand-generated file; loads correctly |
| `generated/gen B - wrong length and bbox.chf` | Wrong derived fields; loads, only the initial zoom is off |
