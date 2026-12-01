# Machine and software notes

Working notes on the machine this project targets and on the vendor software (Mlaser / NexCut). Everything here
came from the vendor manual, the files the software writes, and disassembly/inspection of the install. It is
**not** vendor documentation and may be wrong.

Confidence tags: **[C]** confirmed from bytes/disassembly/load test, **[I]** inferred, **[?]** open.

> The vendor software and manual are not part of this repository, see [THIRD_PARTY.md](THIRD_PARTY.md).
> File formats are in [CHF_AUT_FORMAT.md](CHF_AUT_FORMAT.md). The Ethernet protocol is in
> [CONTROLLER_PROTOCOL.md](CONTROLLER_PROTOCOL.md).

## Goal
YouTube video (Excessive Overkill channel, semi-technical audience): automated laser forming
(bending sheet metal by repeated laser scans, no tooling) plus spot welding, all inside the machine.
Long-term: closed-loop forming (measure bend angle after each pass, decide next pass).

## Machine
- 1200 W CW fiber laser cutter (also CO2; also does cleaning/welding). Gantry flatbed, capacitive height follow.
- Controller: Au3tech NexCut X1, MCC100 / MCC100-MIX motion card (manual: "NexCut X1 Motion Control System User Manual V1.1").
- PC software: NexCut (Windows). Optional embedded touchscreen runs "NexCut_Ubuntu" (Linux/ARM).
- Comms: 10/100 Ethernet. Default PC IP 10.1.1.10/24, controller on 10.1.1.x. Protocol undocumented.
- Parameter/advanced menus password: 3721.
- Laser wiring (Raycus-style): DA1 = analog power, PWM = modulation, DO for red light / enable.

## Known from manual
- `.nc` = G-code (importable / transferable to controller). `.nec` / `.enc` = NexCut offline format.
- Process params are per layer: speed, accel, power %, freq, peak power %, gas type/pressure,
  laser on/off delays, FTC follow height, up (lift) height.
- Engrave process screen shows NO FTC (height follow) section -> may run at fixed Z. UNVERIFIED.
- Manual "Follow" toggle exists on main UI.
- Custom DI can map to Start / Pause / Stop / ZF Go Origin. DO outputs: Process Signal, Standby, Alarm.
  -> external MCU can trigger jobs and detect completion.
- FTC following-error alarm default 5 mm -> forming must run fully follow-OFF, not just large follow height.

## Open questions (to answer from captured/exported files)
1. G-code dialect: how layers/processes are selected; laser on/off codes; follow on/off; Z moves; G4 dwell; gas.
2. Is NexCut .NET? (if so decompile with ILSpy/dnSpy -> protocol, .nec format, dialect)
3. Wireshark: is a job uploaded whole then run on card, or streamed? Discovery broadcast or unicast?
   File-upload + start protocol is the key piece for automation.
4. Controller IP: fixed or configurable?
5. Which power/freq/peak combo gives clean CW output.

## Forming plan notes
- Defocus by raising head (follow off, tens of mm above surface); spot size of a few mm. Measure spot with burns.
- TGM (fast, small spot) bends TOWARD the laser -> flap rises toward head: collision risk, order toolpaths so
  head never passes over raised flaps. Buckling (slower, heat through thickness) can bend away.
- Expect ~0.5–1.5 deg/pass, diminishing per pass; inter-pass cooling dwell matters.
- No oxygen assist; low-pressure air/N2 for lens protection only.
- Bent flaps are mirrors at 1200 W — watch reflections.
- Test workflow: coupon matrix (CSV) -> generated .nc, one layer per condition, round-robin passes;
  fixed camera + OpenCV angle measurement; log angle per pass.
- Closed loop v1: load single-pass job once; MCU triggers Start via DI, waits on Process Signal DO,
  measures, repeats or stops.

## Safety
- Controller protocol likely unauthenticated: keep on isolated network/VLAN, never on general WiFi/internet.
- Physical interlocks are the real safety layer; supervise any remotely triggered job.


## Software findings (first pass, 2026-10-11)
- Vendor build is "Mlaser v0.0.1.51 Beta" (GWeike rebrand of NexCut; PDB path `D:\SC2000\NexCut\NexCut\Release\...`). [C]
- NOT .NET. MainApp.exe + Module\*.dll are native 32-bit MFC/VC10 (boost 1.53). Only Bitmap\next_cut.dll
  (image engraving helper) is .NET 8 -> ILSpy is useful only for that. Rest needs Ghidra/IDA. [C]
- Module roles: NCModule.dll = comms/HAL (UDP, serial, licence), CADModule.dll = file import + G-code interpreter
  (`CInterpMrg`), ParaModule.dll = parameters, MotionCtrl.dll = older card API. [C]
- Phones home if enabled: ipAdd.ini MonitorIP=47.104.17.21:9001, File\sources.txt -> app.gweikecloud.com. [C]

## Import formats
- Open dialog: *.dxf *.chf *.nc *.txt *.cnc *.g *.plt *.svg. Separate "Import Scan G-Code" (*.nc *.cnc *.g).
  Offline/controller files: *.nc *.enc *.encex. SVG goes through SVG\SVG2GCode.exe -> SVG\Output.nc. [C]
- .nc/.txt/.cnc/.g import is GEOMETRY ONLY: G-code is converted to contours, it does not carry process. [C for the
  G switch, I for "nothing else matters"]
  - Words parsed: N G M X Y Z I J K R U A B C F S T P D Q L LP. Comments `;` `#` `(`. Line limit ~900 chars.
  - G codes acted on: G0 (jump), G1, G2, G3, G7, G20/G21/G22 (units), G29, G40/G41/G42, G90/G91. All other G ignored.
  - M02 = end of main program, M17 = end of subprogram, `L <n> <count>` = subprogram call/repeat. No M-code for
    laser/gas/follow found. Missing I or J on an arc is filled with 0. A bare `G1 F..`/`G1 S..` line is reduced to `G1`.
  - Known-good sample: SVG\Output.nc (G17, G90, G0 Z1 / G0 X Y / G1 Z0 F / G2 G3 with I J).
  - [?] How layers get assigned on import (T word? always layer 1?) -> test by importing a 2-contour file.
- .chf = plain text, CRLF, magic `scFlie`, version line, `<Begin Graphs>` ... `####graph NO:n` / `<Glyphs>` /
  `####Gly: n` (type, point count, x,y pairs) / `<Crafts>` (PWM control, guide curve/lead-in, cool points) ... `eof`.
  Easy to generate directly; geometry + per-contour process flags. "eo logo cut.chf" == File\autosave.chf. [C]
- Layer/process files are XML attribute bags (`<PLayerParamN><GP .../>`). Relevant attrs: NoFollow, CutHeight,
  AdvFixHeightCutPos, CutSpeed, CutPower, CutFreq, CutPeakCurrent, CutGasType, CutAirPressure, LaserOnDelay,
  UpHeight, PWMCurveNodes, FreqCurveNodes. Per-layer `NoFollow` exists -> candidate for follow-off forming. [C exists, ? behaviour]
- Global params XML has loop processing: LMP LoopCount / LoopInterval / LoopType, MC LoopManu -> built-in
  repeat-job-N-times-with-interval, likely usable for multi-pass forming with cooling dwell. [C exists, ? behaviour]


## Laser forming parameter research
Literature results and derived starting parameters (fiber 1200 W and CO2 130 W, metals and plastics) are in
../laser_forming/LASER_FORMING_RESEARCH.md. Every value there is tagged by how it was obtained; the starting-point tables are scaled
estimates and have not been run on this machine.

## Gating the laser along a fast path (run-in / run-out) — candidates found 2026-10-11
Goal: head at full speed before the bend zone, laser on only over the bend, any path shape or orientation.
All of this is from parameter names, UI strings (Lang\lang.txt) and current values in "laser software parameters.xml".
NONE of it has been run. [C] = value read from file, [I] = my reading of what the feature does.

Machine numbers [C]: MC.ManuAcc=4000 mm/s2 (cut accel), MC.AccTime=200 ms (process accel time), MC.XFastMoveSpeed=500,
MC.XFastMoveAcc=6000, FCP.MaxSpeed=3000, FCP.MaxAcc=20000. Layer LaserOnDelay is 10-20 ms by default: that is a dwell
with the laser on at the start of every contour, so set it to 0 for forming [I].
Laser on-latency [I, from the vendor's own scan compensation table GRP.FiberScanFlyCompensateStr
"100#0.45,200#0.75,300#1.1,400#1.4,500#1.7" = speed mm/s # offset mm]: about 3.4-4.5 ms fiber, 1.5-1.8 ms CO2.

Candidates, most promising first:
1. Dynamic power (per layer): PowerAdjustWithSpeed=1 + PWMCurveNodes = pairs of (speed %, power %), default
   "0,0,15,35,37,69,59,92,76,100,100,100". A curve like "0,0,90,0,95,100,100,100" should hold the laser off until the
   head is near CutSpeed, on any path, and also cut power wherever the planner slows for a corner. UI: "Dynamic Power",
   "Misc.Power Curves"; related PowerCurveSmoothType, FreqAdjustWithSpeed/FreqCurveNodes. [I]
2. Start / End work segment (per layer): UD_UpEnable, UD_UpLen, UD_UpSpeed, UD_UpAdvEnable ("Enable Laser Control"),
   UD_UpDuty, UD_UpFreq, and UD_Down* (plus end gas pressure). First/last N mm of every contour at their own speed and
   duty. Set speed = CutSpeed and duty as low as it accepts. [I]; minimum duty unknown.
3. Micro-joint used as a laser-off span (per contour, stored in .chf <PWM Control>, so it can be generated).
   Globals: "Enable MicroLink Deceleration" (must be off to fly through), "Mico-link Slow down Velocity",
   "Re-drill in Mico-link position", "non-trace Mico-link" (MC.EnableAdvMicoLink=0, MC.AdvMicLinkPower_Pre=0),
   "Micro Joint at the head of the non-closed graph" (GRP.IsMicoLinkEncloseGraphHead=0). [I]
   Test files: example files/generated/gate A-D (.chf, one joint each; multi-joint layout still unconfirmed).
4. Scan (fly) cutting: menu Scan Cutting > Segment / Arc / Circle. GRP.LineFlyCollineTol=1, LineFlyMaxLen=40 (max gap
   flown across), LineFlyMaxLinkLen=80 (turn-around link), LineFlyStartPos; FCP.FlycutLineOpenPwmForwardCycle=-3,
   FlycutLineColsePwmForwardCycle=-3. .chf has a "<Scan path>" section not yet seen in a sample. [I]
5. Engraving raster: GRP.scanSideLineLength=60 mm overscan each side, "Scan direction" (X or Y only, it appears),
   GRP.AutoScanEngrave=1; "Linear fill" makes hatch lines at any angle (angle, spacing, margin). [I]
6. "Import Scan G-Code": GRP.GCodeAutoScanEngrave=1, GCodeScanSideLineLength=5, GCodeScanDirection=0. Imports raster
   G-code and runs it as a scan with side lines. Format and whether direction is free: unknown. [?]

Also found: a process sequencer in the UI (strings slp*, "LoopParam"): Start Manu, Delay ms, Wait DI (timeout),
Open/Close DO, Start Loop (count), Go Origin. Likely usable for inter-pass dwell and for waiting on the measurement
MCU without touching the Ethernet protocol. [I]

## Processing order caveat (2026-11-11)
File order is NOT the only thing that sets run order. A hand-reordered .chf still ran layer 2 before layer 1 finished;
the app's "run selected layer last" fixed it without changing the .chf. The app writes an order list to
`C260608-1201\Mlaser-v0.0.1.51_Beta\File\ManuContour.dat` (86 of 94 contours; the 8 text graphs are absent). See
CHF_AUT_FORMAT.md sections 2.6 and 2.7 for group/text graph layouts and this finding. [C observed, ? mechanism]
