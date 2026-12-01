# Workflow: from flat pattern to bent part

The loop we used, and the one this repo is built around. Each step names the tool and the files involved.

```
DXF flat pattern --> CAM app --> .chf --> machine (Mlaser) --> bent part
                       ^                                           |
                       |                                  measure the angle
              bend_calculator.py  <---  measurements.json  <-------+
```

## 1. Design the flat pattern

* Draw the unfolded part in CAD, in mm. Cut lines solid, bend lines dashed (see `dxf files/`).
* Laser forming bends **toward the laser** in the normal mode (temperature gradient mechanism): flaps rise toward the
  head. Plan the bend order so the head never passes over a raised flap, and leave generous gaps for the head to move.
* Keep bends to widths the calculator knows (2 to 64 mm, 1 mm stainless) unless you are prepared to calibrate.
* Bent flaps become mirrors at 1200 W. Think about where reflections go.

## 2. Generate the job

1. `python laser_forming_app.py`, open the DXF.
2. Set angle, radius, flange side and order per bend. Use group numbers to interleave bends so heat spreads out
   and each bend gets cooling time between passes.
3. Check the time estimate and the passes shown for each bend. Override only if you have a reason.
4. **Save project** (reproducible) and **Export .chf**.

## 3. Run it

1. Open the `.chf` in Mlaser. Set layer 1 (cut) and layer 2 (forming) process parameters
   ([USAGE.md](USAGE.md#running-the-job-on-the-machine)).
2. Forming layer: head raised and out of focus, follow **off** (the following-error alarm is 5 mm by default, so a
   merely large follow height is not enough), laser-on delay 0, low-pressure air or N2.
3. Test with a scrap coupon, supervised, with the lid closed and eye protection in place.
4. If cooling is a bottleneck, look at the inter-pass options: Mlaser's loop interval, and the "process sequencer"
   delay steps ([MACHINE_NOTES.md](MACHINE_NOTES.md)). Everything there is flagged as untested.

## 4. Measure and feed back

* **A single bent part**: measure the angle with a protractor or CNC probe, type it into the bend's
  *Measured result* in the app, **Save measurement**. It lands in `python/lf_measurements/measurements.json` with all
  process settings next to it.
* **A calibration coupon** (strips of different widths bent with different pass counts): scan the strips flat on a
  1200 dpi flatbed scanner and run `bend_analyzer.py`. Copy the measured angles into the tables in
  `bend_calculator.py`, then regenerate plots with `plot_bend_data.py`. The app reloads the calculator automatically.
* Our coupon files: `laser_forming/1mm SS bend process calibration test*.chf` (variants with cooldown delays) and
  `laser_forming/1mm SS bend test coupon.chf`. Results of the two scans we took: `python/out/*_angles.csv`.

## 5. What we saw (1 mm stainless)

* Angle per pass is small; a 90 degree bend takes tens of passes (see the tables in `python/bend_calculator.py`).
* Compare the baseline and 5 s cooldown datasets in `docs/img/bend_angle_vs_passes.png` and the per-width curves in
  `docs/img/bend_angle_vs_width.png`.
* The literature expects the gain per pass to fall off as the flap rises and tilts away from the beam
  (`docs/img/bend_angle_saturation.png` shows our data against that).
* Literature values and a longer discussion: [LASER_FORMING_RESEARCH.md](../laser_forming/LASER_FORMING_RESEARCH.md).

## Spot welding (same machine)

`laser_welding/` holds our spot-welding experiments on 1 mm stainless: blank layouts
(`test welding blanks.chf`, `cut test welding blanks.chf`), a self-contained job with layer parameters
(`working 1mm stainless spot welding.aut`), and `dxf files/spot welding test tab.dxf`. Open the `.aut` in Mlaser to see
the settings that worked. The `.aut` format is described in [CHF_AUT_FORMAT.md](CHF_AUT_FORMAT.md).

## Closed-loop forming (idea, not built)

Measure the angle with a fixed camera after each pass and decide the next pass. The design sketched in
[MACHINE_NOTES.md](MACHINE_NOTES.md): load a single-pass job once; a microcontroller triggers Start through a digital
input, waits on the "Process Signal" output, measures, and repeats or stops. The controller's Ethernet protocol
([CONTROLLER_PROTOCOL.md](CONTROLLER_PROTOCOL.md)) is the alternative route.
