# Laser forming: published test results and starting parameters

Compiled 2026-10-11 for a flatbed machine with a 1200 W CW fiber laser (about 1070 nm) and a 130 W CO2 laser
(10.6 µm). Covers sheet metal and plastics.

Revised 2026-10-11 after reading three papers supplied as PDFs (not included in this repository, see [docs/THIRD_PARTY.md](../docs/THIRD_PARTY.md)): the Liverpool group's
multi-pass paper (Edwardson et al. 2010), the aluminium fiber-laser paper (Siqueira et al. 2016, which earlier
versions of this file listed under its fourth author, Riva), and the review by Bachmann, Dickey and Lazarus (2020,
earlier listed under Lazarus and Smith). Parts of the review PDF extract as scrambled text; where a number comes
from such a passage it says so. For Edwardson et al. I also extracted the figures and read the curves.

## How to read this file

Every number carries one of these marks, because the sources were not equally accessible:

| Mark | Meaning |
|---|---|
| **[text]** | I read the paper's full text and took the value from it directly. |
| **[fig]** | The value exists only in a plot. Either I report the axis range, or, where I could extract the figure image, values read off the curve by eye (good to roughly ±5%). |
| **[abs]** | Taken from an abstract or a search summary only. I could not open the full paper. Treat as a lead. |
| **[rev]** | Taken from a table in a review paper, where the row alignment in the extracted text was ambiguous. |
| **[comm]** | Hobbyist or vendor source, not peer reviewed. |
| **[calc]** | My own calculation or scaling from the published data. Not a measured result. |

Many publisher sites (ScienceDirect, MDPI, Springer, IOP, Wiley) refused automated access, so several well-known
papers appear here only as **[abs]**. Section 10 lists which ones are worth fetching by hand.

Nothing in section 6 or 8 (the starting points) has been run on your machine.

---

## 1. Summary

- **Expect about 1 to 2° per pass** in the normal mode (temperature gradient mechanism), bending toward the laser.
  Published single-pass values run from 0.1° to about 3°, and up to 4° when the surface is taken near melting.
- **A 90° bend is tens of passes.** The angle per pass rises over the first 5 or so passes as the part warms, then
  declines, more steeply after pass 15 to 20. Section thickening, coating burn-off, work hardening and the rising
  flap tilting away from the beam take over in roughly that order (section 5). Measured example: 1.5 mm mild steel
  reached about 13° after 10 passes, 24° after 20, 40° after 40 and 50° after 57.
- **Cooling between passes dominates cycle time.** Full natural cooling is 60 to 90 s per pass. Forced air or
  nitrogen, or reducing power as the part warms, cuts this several-fold.
- **Your fiber laser is well matched to steel and stainless from about 0.5 to 2 mm.** The closest published setup to
  yours is 1 mm 304 stainless with a 3 mm spot at 50 mm/s and 300 to 800 W, which gave about 1.7 to 4.4° per pass.
- **Above about 3 mm steel, 1200 W becomes marginal.** Studies on 8 mm plate use 2 to 3 kW and up to 210 passes.
- **Aluminium and copper are hard** because they reflect most of the fiber wavelength and conduct heat away fast.
  The one fiber-laser study on bare aluminium (1.6 mm) got 0.07 to 0.32° per pass without melting, and 2.1 to 2.5°
  per pass only when 0.3 to 0.6 mm of the surface remelted.
- **The 130 W CO2 laser can form thin metal (about 0.5 mm) if it is graphite coated.** One study got about 2° per
  pass on 0.5 mm stainless, mild steel and aluminium with 80 W.
- **Plastics are a different process.** The documented method for acrylic is not thermal-stress bending; it is
  softening a band through the full thickness and letting gravity or a jig fold it. It needs many fast, low-power,
  defocused passes. I found almost no peer-reviewed parameter studies for plastics, and the 2020 review confirms
  polymer laser forming is rare. The two studies it cites formed HDPE with a 1 µm laser and a black coating, which
  is a route your fiber laser could try (section 8.6).

---

## 2. Mechanisms and how to choose between them

| Mechanism | Conditions | Result |
|---|---|---|
| Temperature gradient (TGM) | Spot about the size of the sheet thickness up to a few times it; fast traverse; steep temperature gradient through the thickness | Bends **toward** the laser, 1 to 2° per pass **[text]** (Griffiths thesis); "approximately one degree per pass" **[text]** (Edwardson et al. 2010) |
| Buckling (BM) | Spot much larger than thickness; slow traverse; nearly uniform temperature through the thickness | Bends toward **or away**; direction set by pre-bend, residual stress or applied force. Larger angle per pass |
| Upsetting (UM) | Buckling-type heating on a geometry too stiff to buckle | In-plane shortening and local thickening; used for bowls and tubes |

Useful details from the sources:

- A first TGM pass can set the direction for later buckling passes **[text]** (Griffiths thesis).
- Buckling direction can also be set by an external load or by the residual stress left from cold working. Sheet
  that still carried curl from being wound on a roll bent reliably downward **[text]** (Bachmann et al. 2020).
- TGM cannot go much past 90°, because the rising flap blocks the beam. Buckling away from the laser has no such
  limit, and it gives a larger angle per pass because more energy goes in **[text]** (Bachmann et al.).
- The three mechanisms are limiting cases. Near the boundary between TGM and buckling, real parts show a mix of
  bending and in-plane shortening **[text]** (Bachmann et al.).
- Materials with higher thermal conductivity need a faster traverse to hold the gradient **[text]** (Edwardson et
  al. 2010).
- Example windows quoted in the review: TGM on 0.5 to 4 mm sheet with a 5.2 mm beam at 25 mm/s; the first buckling
  report used a 0.12 mm beam at 5 mm/s on 0.1 mm steel foil **[text]** (Bachmann et al., from a scrambled passage,
  citing Arnet and Vollertsen 1995 and Vollertsen, Komel, Kals 1995).
- Bend angle is about linear in line energy for small to moderate angles. That breaks down with small spots and
  as the bend approaches 90° **[text]** (Bachmann et al.).
- Under typical TGM conditions any point is heated for about 0.2 s **[text]** (Griffiths thesis).
- The sheet first bends slightly **away** from the laser (counter-bending) before the final bend toward it. A
  camera watching mid-pass will see this.
- There is a **threshold heat input** below which no bending occurs at all **[abs]** (low-power Nd:YAG studies on
  stainless and 6061).
- There is also an **upper limit**: once the surface melts or the heat reaches the back face, angle per pass stops
  rising and then falls. Several studies report "increases then decreases" with power and with speed **[abs]**.
- One study reports the direction flipping from toward to away at a critical thickness of 0.7 to 0.88 mm for its
  conditions **[abs]**. Thin sheet with a large spot can bend the wrong way.

### Rough mechanism check: modified Fourier number

`F0 = α · d / (s² · v)` with thermal diffusivity α, spot diameter d, thickness s, speed v **[text]** (Cheng,
Birnbaum, Yao 2005). In that paper F0 = 0.7 behaved as TGM and F0 = 6.3 behaved as upsetting. Treat **F0 below
about 1 as TGM** and several or more as buckling/upsetting. This is a rule of thumb.

Thermal diffusivity, averaged over 100 to 500 °C **[text]** (Lubiano et al. 2000, Table 1):

| Material | α (mm²/s) | Conductivity (W/m·K) | Expansion (µm/m·K) | Melting (K) |
|---|---|---|---|---|
| 304 stainless | 5.5 | 22 | 17.8 | 1723 |
| 1010 carbon steel | 12.9 | 53 | 12.9 | 1809 |
| 1100 aluminium | 90.6 | 222 | 24.6 | 916 |

Worked checks against published TGM setups **[calc]**:

| Setup | F0 |
|---|---|
| 1.5 mm mild steel, 5.5 mm spot, 35 mm/s | 0.90 |
| 1 mm 304, 3 mm spot, 50 mm/s | 0.33 |
| 0.6 mm 304, 3.08 mm spot, 90 mm/s | 0.52 |

The consequence for aluminium: to keep F0 under 1 on 1.5 mm sheet, d/v must be under about 0.03 s, for example a
2 mm spot at more than 60 mm/s. That forces high power into a small spot, which is why aluminium is difficult.

### Simple model

The two-layer model (Vollertsen), as given by Lubiano et al. **[text]**:

`angle per pass ≈ 2 · αth · P · A / (ρ · cp · v · s²)`

with expansion coefficient αth, power P, absorptivity A, density ρ, specific heat cp, speed v, thickness s.
Edwardson et al. 2010 quote Vollertsen's own result with a factor of 3 in place of the 2 **[text]**, and note that a
second Vollertsen model (residual stress) gives an inverse-cube dependence on thickness.

What it is good for: **scaling**. Angle per pass goes with absorbed line energy `A·P/v` and inversely with
thickness squared. What it is not good for: absolute values. Lubiano found it over-predicted aluminium by almost
6 times, and for 1.5 mm mild steel it gives about 2.8° (factor 2) or 4.2° (factor 3) where 1 to 2° is measured
**[calc]**. It ignores conduction, counter-bending and melting. As Edwardson et al. point out, with constant inputs
it also predicts no fall-off with pass number.

### Quantities used to compare tests

- Line energy `LE = P / v` (J/mm).
- Areal energy density `P / (d · v)` (J/mm²). One paper multiplies by absorptivity and number of scans and calls it
  accumulated energy density **[text]** (Zhang et al. 2024).

---

## 3. Absorptivity and surface preparation

This is the largest uncertainty when moving parameters between lasers.

| Surface and wavelength | Absorptivity | Source |
|---|---|---|
| 304 stainless, bare, Yb fiber | 0.40 | **[abs]** UC Chile absorptance study |
| 304 stainless, bare, 1030 nm disk laser | 0.415 measured | **[text]** Kügler and Vollertsen 2019 |
| 304 stainless, graphite spray, Yb fiber | 0.64 | **[abs]** UC Chile |
| Graphite-coated cold-rolled stainless vs. incidence angle | 0.66 to 0.71 from 0 to 50°, falling to 0.44 at 80° | **[abs]** UC Chile |
| Mild steel, graphite coated, CO2 | 0.8 assumed in a simulation that matched experiment | **[text]** Griffiths thesis |
| Thin sheet, graphite coated, CO2 | 0.7 assumed | **[text]** Lubiano et al. |
| Bare metals at 10.6 µm (CO2) | about 0.02 | **[text]** Edwardson et al. 2010 |
| Graphite-coated metals, CO2, overall coupling | 0.6 to 0.8 depending on substrate | **[text]** Edwardson et al. 2010 |
| AA6013 aluminium, bare, Yb fiber | 0.30 assumed in simulation, chosen to match the observed laser marks | **[text]** Siqueira et al. 2016 |
| Copper, polished, 1070 nm | 0.04; 0.113 after surface structuring | **[abs]** TU Dresden |
| Copper or aluminium near 1070 nm | about 5% (95% reflective) | **[abs]** patent text |
| PMMA at 10.6 µm | about 0.92 | **[abs]** |

Behaviour over repeated passes:

- **Bare stainless gets more absorptive as it oxidises.** Absorptivity rose roughly linearly with pass count from
  41.5%. Ignoring this changed predicted bend angle by under 5% for 5 passes but by 49% for 50 passes **[text]**
  (Kügler and Vollertsen).
- **Graphite burns off.** On mild steel with CO2, burn-off only became harmful after about 35 passes **[text]**
  (Griffiths thesis).
- **Whether recoating helps depends on the material.** On 1.4 mm Ti-6Al-4V, forming had "all but stopped" after 20
  passes as the graphite degraded, and re-spraying brought the rate back close to its starting level. Burn-off is
  worse on low-conductivity substrates such as titanium than on mild steel **[text]** (Edwardson et al. 2010). On
  mild steel, removing and re-applying graphite after 30 passes *reduced* the cumulative angle, though it made the
  per-pass angle more consistent **[text]** (Griffiths thesis). One aluminium study re-sprayed every three passes
  **[text]** (Roohi et al.).
- **Uncoated surfaces darken with repeated passes**, much like laser marking, which raises absorption. At fixed
  settings that can overheat and damage the surface on later passes. An inert shroud gas prevents the darkening
  but leaves the lower bare-metal absorption **[text]** (Edwardson et al. 2010).
- Nearly all metals are almost fully reflective at 10.6 µm. They absorb better near 1 µm, but copper, aluminium and
  silver stay fairly reflective there. Copper absorbs far better in the green, at 514 nm **[text]** (Bachmann et al.,
  from a scrambled passage).
- Surface roughness along the scan path rose by only about 0.5 µm after 100 passes **[text]** (Bachmann et al.,
  citing Kügler and Vollertsen 2018).
- **Laser-marking the bend line** to darken it was used instead of graphite in the most relevant fiber-laser study,
  and it "greatly increases the absorption rate" **[text]** (Nikolov et al. 2023). Their marking pass: 200 W average,
  25 mm/s, 5000 Hz, 15% duty. This is attractive for you because the machine can do it in the same setup.
- Rougher (sandblasted) surfaces and thicker coatings raise the bend angle **[text]** (Safari et al. 2020 review).
- Cement and lime coatings have also been tested; cement gave more bending than lime **[text]** (Safari et al. 2020).

---

## 4. Published results: metals

LE is power divided by speed **[calc]**. "Dark" means graphite coated or otherwise blackened.

### 4.1 Stainless steel

| Sheet | Laser | Power | Spot | Speed | LE (J/mm) | Surface | Result | Source |
|---|---|---|---|---|---|---|---|---|
| 304, 0.5 mm, 80×80 | CO2 | 80 W (range 64 to 95) | 0.35 mm focused | 10 mm/s (max 15) | 8 | Graphite; N2 forced cooling to ambient between scans | **1.8° per pass** over first 4 scans; per-pass angle *increased* with further scans | **[text]** Lubiano 2000 |
| 302, 0.3 mm, 55×25 | CO2 | 60 W | 0.5 mm | varied | | Graphite | Used for S-shaped path validation | **[text]** UC Chile group 2018 |
| 304, 0.6 mm | Yb fiber | 29 W | 1.2 mm | 10 mm/s | 2.9 | Graphite | Multi-pass circular paths; angle values in figures | **[text]** UC Chile group 2018 |
| 304, 0.6 mm, 50×76 | Disk, 1030 nm | 250 W, ramped from 125 W over the first and last 0.5 mm | 3.08 mm (50 mm defocus) | 90 mm/s | 2.8 | Bare, no shield gas | 1 to 100 cycles run; bend angles in figure | **[text]** Kügler and Vollertsen 2019 |
| **304, 1 mm, 100×50** | **Fiber, 1076 nm** | **200 to 800 W, adjusted per pass** | **3 mm** | **50 mm/s** | 4 to 16 | Laser-marked dark; argon 15 L/min | See the table below | **[text]** Nikolov et al. 2023 |
| 304L, 1 mm | Yb fiber, 2 kW class | not in abstract | not in abstract | not in abstract | | | 9.2° after 5 scans with 82 µm melt depth ("melt-assisted") | **[abs]** Raza et al. 2021 |
| 304, 0.5 to several mm | CO2, 2 kW | varied | varied | varied | | | 0.5° to 70° depending on conditions and passes | **[abs]** Majumdar et al. 2004 |
| 304, about 0.1 mm foil | Fiber marker, 1064 nm, 20 W | 2 W | focused | 30 mm/s | 0.07 | Bare | Folds built up over many passes; 1 to 2 s delay between passes | **[text]** Hao et al. 2020 (simulation inputs validated on 75 µm sheet) |

**Nikolov et al. 2023 in detail**, because it is the closest match to your fiber laser. Sheet: 1 mm 304. Each pass
is 50 mm long (1 s). Power was reduced pass by pass to hold a constant peak surface temperature. Pass counts are my
reading of laser-on time **[calc]**.

| Target peak temperature | Dwell between passes | Power range used | Total angle | Passes | Angle per pass | Total time |
|---|---|---|---|---|---|---|
| 700 °C | 3.5 s | about 200 to 400 W | 23.5° (could not exceed 25°) | about 200 | 0.12° | 879 s |
| 1000 °C | 3.5 s | about 300 to 500 W | 34.2° | about 20 | 1.7° | 242 s |
| 1300 °C | 3.5 s | about 500 to 800 W | 33.3° | about 10 | 3.3° | 217 s |
| 1000 °C | 90 s | about 400 to 800 W | 34.0° | about 11 | 3.1° | 988 s |
| 1300 °C | 90 s | about 400 to 800 W | 34.8° | about 8 | 4.4° | 727 s |

Their conclusions **[text]**: almost all the bending happens above 800 °C; forming barely works at a 700 °C peak;
a short dwell with power management is about three times faster overall, while full cooling uses 30 to 80% less
laser-on time per degree. Holding temperature constant with a short dwell "requires careful manual work or
automation". Power ranges are read from plots **[fig]**.

### 4.2 Mild and carbon steel

| Sheet | Laser | Power | Spot | Speed | LE (J/mm) | Surface | Result | Source |
|---|---|---|---|---|---|---|---|---|
| 1010, 0.5 mm, 80×80 | CO2 | 80 W (64 to 95) | 0.35 mm | 10 mm/s | 8 | Graphite; N2 cooling | **2.1° per pass** over first 4 scans, then decreasing | **[text]** Lubiano 2000 |
| 1010 (St12), 1 mm, 100×100 | Nd:YAG, 1064 nm | 190 to 240 W | 1.2 mm | 3 to 4 mm/s | 50 to 80 | Cleaned with alcohol, uncoated | Single-pass angle rises with power; plot spans 0.7 to 1.9° | **[fig]** Hoseinpour Gollo et al. 2011 |
| **1010, 1.5 mm, 80×80** | CO2, 10.6 µm | **760 W** | **5.5 mm** | **35 mm/s** | 21.7 | Graphite; 60 s dwell | TGM, **1 to 2° per pass**; constant for 15 to 20 passes, then falling; runs of 60 passes | **[text]** Griffiths thesis 2012 |
| **Mild steel CR4 (AISI 1010), 1.5 mm, 80×80** | CO2, 1.5 kW | **760 W** | **5.5 mm** | **30 mm/s** | 25.3 | Graphite; edge clamped; 60 s dwell; 60 passes | The group's "optimum" condition for this material. About 1° per pass; rises over the first 5 passes, then falls steadily. Simulated peak surface temperature 971 °C | **[text]** Edwardson et al. 2010 |
| 1010, 2 mm uniform and 1 to 3 mm tapered, 80×80 | CO2, 1.5 kW | 1000 W | 8 mm | 20 mm/s | 50 | Graphite | 3 and 10 scans shown; plotted angle axis 1.8 to 2.4 | **[fig]** Cheng, Birnbaum, Yao 2005 |
| Mild steel, 0.8 mm | Fiber cutting machine, up to 1000 W | varied | varied | varied | | | Buckling mechanism. Angle rises then falls with power and with speed; rises with spot diameter and sheet width | **[abs]** Yadav, Yadav, Kant 2023 |
| Mild steel, 2 mm strips | Fiber | 400 to 1000 W | 2 to 10 mm | 17 to 42 mm/s | | | Maximum 20.4° at 1000 W and 17 mm/s. **Electromagnetic-force assisted**, pass count unknown | **[abs]** |
| St12 | not stated | 1600 to 2400 W | | 65 to 93 mm/s | | | 1 to 5 passes | **[abs]** Kazemi Ghouhaki et al. 2025 |
| DP980, 1.8 mm, 80×80 | QCW fiber, 1070 nm, 30 to 280 W | 220 W | 2.5 mm (10 mm defocus) | 5 to 30 mm/s | 7 to 44 | not stated | 1 scan at 5 mm/s: **0.69°**. 3 scans at 15 mm/s (same total energy): **0.93°**. Multiple scans gave at least 26% more than one slow scan | **[text]** Zhang et al. 2024 |
| AH36, 1 to 2 mm strips, 20 to 40 mm wide | not stated | 500 to 700 W | 7.6 to 11.4 mm | 13 to 17 mm/s | | | Multi-pass | **[rev]** Fetene et al. |
| IS 2062 mild steel, 4 and 8 mm | Fiber, 2 kW | varied | varied | varied | | | Multi-pass; values not in abstract | **[abs]** Ahemad et al. |
| FE-410, 8 mm | CO2 | 2 to 3 kW | 9 to 13 mm | 10 to 30 mm/s | | | 1 to 210 passes | **[abs]** |

**Edwardson et al. 2010 in detail**: 1.5 mm mild steel, 760 W CO2, 5.5 mm spot, 30 mm/s, graphite coated, one edge
clamped, 60 s dwell. Values read from their Figure 1(b) **[fig]**; the per-pass points scatter by about ±0.2°.

| After pass | Total angle | Angle per pass (trend) |
|---|---|---|
| 1 | about 1° | 1.05° |
| 5 | about 6° | 1.35° (the peak, passes 4 to 7) |
| 10 | 13° | 1.25° |
| 20 | 24° | 1.0° |
| 30 | 33° | 0.9° |
| 40 | 40° | 0.65° |
| 50 | 46° | 0.5° |
| 57 | 50° | 0.3° |

A separate run in their Figure 1(a) reached about 30° in 27 passes, consistent with the table.

### 4.3 Aluminium and magnesium

| Sheet | Laser | Power | Spot | Speed | Surface | Result | Source |
|---|---|---|---|---|---|---|---|
| 1100, 0.5 mm, 80×80 | CO2 | 80 W (and 95 W) | 0.35 mm | 10 mm/s | Graphite; N2 cooling | **2.0° per pass** over first 4 scans, then the largest fall-off of the three metals tested | **[text]** Lubiano 2000 |
| **AA6013-T4, 1.6 mm, 100×50** | **Yb fiber (IPG YLR-2000), no coating** | 200, 500, 1000 W | 0.6 mm in the text, 0.8 mm in the table; head 5 mm above focus | 3, 10, 30 mm/s | Bare; helium 15 L/min; head tilted 5° | **0.07 to 2.52° per pass**; see the table below | **[text]** Siqueira et al. 2016 |
| AA5251, 2 mm, 80×80 | CO2 | 500 W | 5 mm | 45 mm/s | Graphite | The Liverpool group's "optimum" multi-pass condition for this alloy. About 8° after 5 passes, 17° after 10, 31° after 20 and 39° after 27: roughly 1.7° per pass early, 1.2° late | **[text]** settings, **[fig]** angles, Edwardson et al. 2010 |
| AA2024, 0.8 mm | CO2 | 250 to 1300 W | 10 mm | 10 to 140 mm/s | Graphite | 0.3 to 6° per scan | **[text]** Watkins et al., as cited by Siqueira et al. |
| Aluminium, graphite coated | Fiber | 200 W | 0.5 mm | 3 mm/s | Graphite | 0.04 to 0.13 rad (2.3 to 7.4°) depending on number of runs | **[abs]** 2026 follow-up |
| 6061-T6, 3, 4 and 5 mm, 100×50 | Pulsed CO2, 1800 W max | 1125 to 1375 W | 5 to 7 mm in simulation; 1 mm stated for experiments | 15 to 18 mm/s | Graphite, re-sprayed every 3 passes | Angle rises with through-thickness temperature difference; best with high power, small spot | **[text]** Roohi et al. 2016 |
| Al 2024 | Fiber | | | | | Angle rises with passes; falls with speed and spot diameter | **[abs]** |
| Mg M1A, 1.9 mm, 70×40 | CO2 | 300 to 500 W | 3.9 to 7.7 mm | 17 to 50 mm/s | | Up to 18° in 10 scans | **[rev]** + **[abs]** Kant and Joshi |

**Siqueira et al. 2016 in detail**, because it is the only bare-aluminium fiber-laser data here. Sheet: 1.6 mm
AA6013-T4, one pass across the 50 mm width, one edge clamped, angle from a dial gauge at the free end. LE is
**[calc]**.

| Condition | Power | Speed | LE (J/mm) | Surface after one pass | Angle per pass |
|---|---|---|---|---|---|
| A | 1000 W | 3 mm/s | 333 | Remelted, 0.3 mm deep | 2.11 to 2.52° (A to D as a group) |
| B | 1000 W | 10 mm/s | 100 | Remelted, 0.5 mm deep | 2.11 to 2.52° |
| C | 1000 W | 30 mm/s | 33 | Remelted, 0.6 mm deep, **porosity** | 2.5°, the highest; authors reject this condition |
| D | 500 W | 3 mm/s | 167 | Remelted, 0.4 mm deep | 2.11 to 2.52° |
| E | 500 W | 10 mm/s | 50 | Faint remelted track | 0.74° |
| F | 500 W | 30 mm/s | 17 | Remelted track | 0.62° |
| G, H, I | 200 W | 3, 10, 30 mm/s | 67, 20, 7 | No visible change | 0.07 to 0.32° |

Their findings **[text]**:

- Melting the surface raised the angle roughly tenfold over solid-state heating. They conclude that
  solidification shrinkage matters more than thermal expansion in this alloy.
- Remelt depth never exceeded 38% of the thickness, and the simulated back-face temperature stayed below melting.
- Hardness was 100 to 160 HV everywhere (base metal about 100 HV), so no softening.
- Their simulation, with 30% absorptivity, predicted about half the measured angles. They attribute this to the
  clamp, which the model left out.
- Applied to laser-welded T-joints, one to three passes removed about 80% of the weld distortion (up to about 5°),
  with no clear dependence on the number of passes.
- Low-power, no-melt settings avoid metallurgical concerns but bend far less.

### 4.4 Titanium

| Sheet | Laser | Power | Spot | Speed | Result | Source |
|---|---|---|---|---|---|---|
| CP Ti, 3.2 mm, 200×50 | Nd:YAG, 4.4 kW | 1.5 kW | 12 mm | 20 to 30 mm/s | 23 parallel lines at 50% overlap. 3 scans per line at 30 mm/s gave a 240 mm radius; 6 scans at 20 mm/s gave 120 mm. Spot temperatures 1050 to 1500 °C | **[text]** PMC6428275 |
| Ti-6Al-4V, 1 mm | CW fiber, 400 W max | optimum reported 50.6 W | varied | 1.8 mm/s | Angle rises with energy density to a threshold, falls with spot size | **[abs]** Hamid et al. 2022 |
| Ti-6Al-4V | | | | | 0.88° maximum at 15 J/mm line energy. Melting, oxidation and cracking at high power | **[abs]** 2024 |
| Ti-6Al-4V, 0.75 to 2.25 mm | | 125 to 375 W | 1.5 to 3 mm | 10 to 30 mm/s | Parameter window of a regression study | **[abs]** |
| Ti-6Al-4V, 1 mm, 70×30 | | 1000 W | 5.5 mm | 20 mm/s | Preloaded (force-assisted) bending | **[abs]** |
| Ti-6Al-4V | | | | | Angle about linear in number of scans; too much energy reduces angle; falls sharply with thickness | **[abs]** |
| Ti-6Al-4V, 1.4 mm, 80×80 | CO2 | 900 W | 5.5 mm | 45 mm/s | The Liverpool group's "optimum" condition, graphite coated. Per pass: 0.85° on pass 1, peak 1.2° at passes 4 to 5, then falling to about zero by pass 14. Total stalled at about 10°. After re-spraying at pass 20 the rate recovered to 0.6 to 0.8° per pass and the total reached 15° by pass 30 | **[text]** settings, **[fig]** angles, Edwardson et al. 2010 |

Titanium needs inert gas cover. Uncoated Inconel 718 coupons were formed under argon with no coating **[text]**
(Cheng, Birnbaum, Yao 2005). Preliminary reports suggest laser forming leaves unfavourable grain structures in
titanium, which matters for fatigue-critical parts **[text]** (Bachmann et al.).

### 4.5 Copper, brass, silver and foils

- Copper reflects about 96% at 1070 nm when polished **[abs]**. It is "highly reflective" at 1.064 µm, so forming it
  there needs substantially more power or a different wavelength **[text]** (Bachmann, Dickey, Lazarus 2020). Its
  high conductivity also means the scan must be much faster than for stainless **[abs]**.
- Copper needs about four times the power of tungsten to fold at the Nd:YAG wavelength **[abs]** (search summary of
  the same review; I did not find this sentence in the readable part of the PDF).
- Thin copper has been folded at 10 W and 100 mm/s **[abs]** (foil thickness not given).
- A 20 W Nd:YAG marking laser cut and folded nickel foil into cubes and aeroplane shapes with no coating, using TGM
  for upward folds and buckling for downward folds **[text]** (Bachmann et al., describing Lazarus and Smith 2017).
  Faster scans give the toward-laser mode; slower scans let heat through and give buckling **[abs]**. Many of those
  parts relied on 90° folds being self-limiting, so precise settings were not needed **[text]**.
- Copper inductor coils were cut and folded on a laser cutter. A full 90° bend took as many as 150 passes **[text]**
  (Bachmann et al., citing Lazarus, Bedair, Smith 2018).
- On copper-Kapton laminate with a fiber engraver, the angle per pass tapers off; raising power by about 3% when it
  levels out extended the reachable angle from 60° to 90° **[text]** (Fibercuit, Yan et al. 2022).
- Pulsed-laser bending of C194 copper alloy: angle rises then falls with power and with defocus distance, falls
  with speed, rises with scan count **[abs]**.
- Silver, sterling, copper, stainless and aluminium were laser formed with a 1200 W CO2 laser in a silversmithing
  project; each metal needed its own parameter envelope, and silver's high diffusivity made it the hardest **[text]**
  (Silve 2006). No numbers are given.

---

## 5. Process behaviour that affects planning and closed-loop control

**Angle per pass is not constant.**

- Roughly constant for the first 15 to 20 passes, then falling **[text]** (Griffiths thesis).
- In the first few passes it can *rise*, because the part warms up; on 1.5 mm mild steel this lasted until about
  the fourth pass **[text]** (Griffiths thesis).
- Listed causes of the later fall-off: strain hardening, section thickening at the bend line, changing
  absorption, heat build-up reducing the gradient, and geometry **[text]** (Griffiths thesis; Safari review).
- Edwardson et al. 2010 assign each cause to a pass range for one case: 1.5 mm mild steel, 760 W, 5.5 mm, 30 mm/s,
  graphite coated, one edge clamped, 60 s dwell, 60 passes **[text]**. All five act from the first pass; the table
  shows when each dominates. The authors stress that the pass numbers shift with material, settings, dwell,
  clamping and coating.

| Cause | Dominant over passes | Evidence given |
|---|---|---|
| Heat build-up (this one helps) | 1 to 5 | Bulk temperature climbs until it levels off at about pass 5, raising the angle per pass |
| Section thickening at the bend line | 5 to 15 | The bend line bulges; the growth has largely stopped by pass 15 |
| Coating degradation | 15 to 60 | Burn-off visible from about pass 15 |
| Strain hardening | 20 to 60 | Micro-hardness up 25% by pass 20 and still rising at pass 60 |
| Geometry (beam landing on the tilted flap) | 40 to 60 | Calculated achievable angle per pass down 25% by pass 40 |

Numbers behind that table, read from the paper's figures **[fig]**:

| Quantity | Values |
|---|---|
| Thickness at the bend line (starts 1.50 mm) | 1.58 mm at pass 5, 1.65 at pass 10, 1.68 at pass 20, then flat at 1.72 mm (edge clamped) or rising to 1.78 mm by pass 40 to 60 (V-block). About 15 to 19% thicker |
| Micro-hardness through the section (as received about 140 HV) | 160 to 178 HV after 5 passes, up to about 210 HV after 20, up to about 232 HV after 60, peaking 0.65 mm below the surface |
| Temperature 10 mm from the scan line, 60 s dwell | Peaks of 75, 93, 100, 106, 110 and 112 °C on passes 1 to 6; between passes it fell only to 42 °C after pass 1 and 66 °C after pass 5 |
| Predicted angle per pass against existing bend angle (edge clamped) | 1.12° when flat, 1.06° at 20°, 0.98° at 30°, 0.86° at 40°, 0.69° at 50°, 0.48° at 60° |
| V-block against edge clamp, same settings | Identical to about 20° (15 passes). After 60 passes: about 59° in the V-block, 51° edge clamped |

- Geometry: as the flap rises, the half of the spot that lands on it stretches into an ellipse and its energy
  density drops. The footprint area is `(π·R²/2)·(1 + 1/cos(bend angle))` **[text]** (Edwardson et al. 2010). The
  effect becomes significant from about 35 to 40° **[text]** (Griffiths thesis; Edwardson et al.).
- **Clamping changes this.** With the sheet resting in a V-block so that both sides rise, each side sees only half
  the bend angle, and the fall-off at 30 to 40° and above was "significantly less" than with one edge clamped
  **[text]** (Edwardson et al. 2010).
- Material matters: 0.5 mm aluminium and mild steel showed decreasing increments, while 304 showed *increasing*
  increments **[text]** (Lubiano et al.).
- Achieving a larger total angle needs a higher peak temperature: at a 700 °C peak, 1 mm 304 stalled below 25°
  **[text]** (Nikolov et al.).

**Cooling and dwell.**

- 60 s natural-cooling dwell on 1.5 mm mild steel **[text]** (Griffiths); 90 s on 1 mm 304 **[text]** (Nikolov).
- Forced nitrogen between scans, back to ambient **[text]** (Lubiano); compressed air on the underside **[text]**
  (Griffiths).
- Forced air cooling significantly improved multi-scan bending compared with natural convection **[text]** (Safari
  review). Forced cooling of the underside increased angle and reduced melting on aluminium, most at high power,
  low speed and many scans **[abs]** (Yadav and Kant).
- Water cooling on 304L tube shortened the time per degree by 8 to 13 times **[abs]**; cooling too close to the beam
  raised residual stress.
- Too short a dwell at constant power raises the peak temperature every pass until the surface melts **[text]**
  (Nikolov).
- Even with a 60 s dwell, 1.5 mm mild steel did not cool fully: the peak temperature near the scan line rose pass by
  pass and levelled off after the first few passes **[text]** (Edwardson et al. 2010).
- Deliberately shortening the dwell so each pass builds on the last (the "double pass" technique) has been used on
  thick sections, as long as nothing melts **[text]** (Edwardson et al. 2010).
- Cooling methods compared in the review: compressed gas on either face, resting the underside in a water bath,
  and circulating liquid under the sheet. All brought cooling down to seconds, and the plain water bath was judged
  enough on its own. Reports disagree on whether forced cooling also raises the angle per pass **[text]** (Bachmann
  et al.).

**Edge effects.** The bend angle varies along the scan line and the bend edge comes out slightly curved.

- The exit edge deflects more, because heat cannot conduct away ahead of the beam **[text]** (Griffiths).
- Fixes reported: reduce line energy over the second half of the pass by speeding up **[text]** (Griffiths,
  simulated); ramp power up and down over the first and last 0.5 mm to avoid melting the edges **[text]** (Kügler and
  Vollertsen).
- Extra cooling did **not** reduce edge effects in one study **[abs]** (Thomsen et al. 2018).
- Applied forces reduced edge effects by up to 80% **[text]** (Safari review).

**Scan strategy.**

- For the same total energy, several faster scans bend more than one slow scan (at least 26% on DP980) **[text]**
  (Zhang et al. 2024).
- Alternating scan direction between passes increased the angle in one model study **[abs]**.
- Closely spaced parallel lines give a radius instead of a sharp bend; smaller spacing gives a tighter radius
  **[text]** (Silve). A raster pattern with 0.5 mm step at 7.5 mm/s from a 60 W CO2 laser produced controlled
  curvature in thin 302 stainless **[text]** (Laser Focus World article on Ramos-Grez's work).
- Forming a pair of bend lines alternately keeps the laser working while the other line cools **[text]**
  (LaserOrigami).

**Material condition after forming.**

- Mild steel: micro-hardness in the bend rose 25% by pass 20 and kept rising to pass 60. At 760 W, 5.5 mm and
  30 mm/s the simulated surface peaked at 971 °C, spent about 0.06 s above 723 °C and cooled at about 1000 °C/s, so
  some martensite is possible **[text]** (Edwardson et al. 2010). Carbon from the graphite coating can diffuse in
  only if the surface reaches austenite **[text]** (Griffiths).
- Aluminium AA6013-T4: hardness stayed between 100 and 160 HV in base metal, heat-affected and remelted zones
  **[text]** (Siqueira et al. 2016).
- Several metals show reduced corrosion resistance along the laser track, though some alloys improved **[text]**
  (Bachmann et al.).
- DP980: best bending when the peak temperature is between Ac1 and Ac3; excessive temperature causes grain growth
  and hinders bending **[text]** (Zhang et al. 2024).
- No springback, which is the main accuracy advantage over press bending **[text]** (Hoseinpour Gollo et al.).

**Measurement methods used in the literature**, relevant to your closed-loop plan:

| Method | Detail | Source |
|---|---|---|
| Side-view digital camera, angle extracted in CAD | ±0.5° | **[text]** Lubiano |
| Laser triangulation range finder between passes | 100 mm range, 220 mm standoff | **[text]** Griffiths |
| 2D laser line scanner on the underside | 20 Hz, viewing at about 35° | **[text]** Nikolov |
| Thermal camera for peak temperature | 50 Hz, used to choose power per pass | **[text]** Nikolov |
| Per-bend feedback for 2D free curves | statistical model plus error compensation | **[abs]** Kim and Na 2005 |
| Iterative 3D forming | re-plan the scan from the error after each pass; speed as the control variable | **[abs]** Edwardson et al. 2005 |
| Scan speed adjusted pass by pass to reach a target angle | earliest feedback system reported; used on a car door panel, which had to be flipped by hand for bends in the other direction | **[text]** Bachmann et al., citing Thomson and Pridham 1997 |
| Dial gauge at the free end, zeroed on the flat sheet | resolved single-pass angles down to 0.07° | **[text]** Siqueira et al. 2016 |

---

## 6. Starting points for the 1200 W fiber laser

All **[calc]** unless the last column says "measured": scaled from section 4, not tested. Method: hold the Fourier number under about 1, hold spot diameter
at 3 to 4 times thickness, and match absorbed line energy divided by thickness squared to the nearest published
case. Absorptivity assumed 0.40 bare and 0.64 dark for steels at 1070 nm (section 3). I found no measured value
for bare mild steel at this wavelength and assumed it matches stainless.

| Material | Thickness | Surface | Spot | Speed | Power | Expect | Anchored to |
|---|---|---|---|---|---|---|---|
| 304 stainless | 0.5 to 0.6 mm | Bare | 3 mm | 90 mm/s | 250 W | under 1° per pass; watch bend direction | Kügler and Vollertsen |
| 304 stainless | 1.0 mm | Dark (laser-marked or graphite) | 3 mm | 50 mm/s | 300 to 500 W | 1.5 to 3° per pass | Nikolov et al. (direct match) |
| 304 stainless | 1.0 mm | Bare | 3 mm | 50 mm/s | 450 to 750 W | 1.5 to 3° per pass | Nikolov, scaled by 0.64/0.40 |
| 304 stainless | 2.0 mm | Dark | 6 mm | 25 mm/s | 800 to 1100 W | about 1° per pass | Scaled by thickness squared |
| Mild steel | 1.0 mm | Bare | 3.5 mm | 50 mm/s | 700 to 1000 W | 1 to 2° per pass | Griffiths, scaled |
| Mild steel | 1.5 mm | Dark | 5.5 mm | 35 mm/s | 900 to 1000 W | 1 to 2° per pass | Griffiths (same absorbed power) |
| Mild steel | 1.5 mm | Bare | 5 mm | 25 to 30 mm/s | 1200 W | about 1° per pass | Griffiths, at your power limit |
| Mild steel | 2.0 mm | Dark | 7 to 8 mm | 20 to 25 mm/s | 1200 W | about 1° per pass | Griffiths and Yao |
| Mild steel | 3.0 mm | Dark | 9 mm | 10 mm/s | 1200 W | under 1° per pass; marginal | Extrapolated |
| Aluminium (6xxx) | 1.6 mm | Bare, inert gas | 0.6 to 0.8 mm | 10 to 30 mm/s | 200 W | 0.1 to 0.3° per pass, no visible mark | Siqueira et al. (measured) |
| Aluminium (6xxx) | 1.6 mm | Bare, inert gas | 0.6 to 0.8 mm | 10 mm/s | 500 W | about 0.7° per pass, faint remelted line | Siqueira et al. (measured) |
| Aluminium (6xxx) | 1.6 mm | Bare, inert gas | 0.6 to 0.8 mm | 3 to 10 mm/s | 1000 W | 2.1 to 2.5° per pass, remelted 0.3 to 0.5 mm deep | Siqueira et al. (measured) |
| Ti-6Al-4V | 1 mm | Bare, argon cover | 2 to 3 mm | 20 to 30 mm/s | 150 to 350 W | under 1° per pass | Abstract-level windows only |
| Ti-6Al-4V | 1.4 mm | Dark, argon cover | 5.5 mm | 45 mm/s | 900 to 1100 W | about 1° per pass at first; expect to re-darken every 15 to 20 passes | Edwardson et al. (CO2 at 900 W with graphite) |

Notes:

- **Start at the low end of each power range** and raise it until the pass leaves a temper-colour track without a
  melted, glossy line. For 304 the useful window is a peak of roughly 1000 to 1300 °C.
- **Set spot size by defocus and measure it.** Published examples: 10 mm of defocus gave 2.5 mm **[text]** (Zhang);
  50 mm gave 3.08 mm on a long-focal-length scanner **[text]** (Kügler). Your cutting head will diverge faster than
  that scanner. Burn a short line on painted or anodised scrap at several heights and measure the width.
- **Cooling:** begin with full cooling (60 to 90 s, or an air blast until cool to the touch) so results are
  repeatable, then shorten.
- **Ramp or shorten at the edges.** Start and stop the laser slightly inside the sheet edge, or ramp power, to avoid
  melted corners.
- **Plan on reducing power as the part warms** if you shorten the dwell; Nikolov's power fell by roughly a third to
  a half over a run.
- **Aluminium and copper back-reflection:** a defocused beam on bare reflective metal at normal incidence sends
  most of the power back up. Check what your source's back-reflection protection allows before trying bare
  aluminium or copper, and prefer a dark coating. Siqueira et al. tilted the head 5° for their bare-aluminium
  runs **[text]**, which a flatbed cutting head normally cannot do.
- **Aluminium at 1000 W and 30 mm/s gave porosity** in the remelted line in the published tests, so stay at 10 mm/s
  or below if you go to melt-assisted settings.
- **On long runs, re-darken the line about every 15 to 20 passes**, and expect the angle per pass to fall from
  around pass 15 regardless (section 5).
- **Past about 40°, a clamp that lets both sides rise** loses less to the tilted-flap effect than clamping one edge.
- **Above 3 mm steel** I would not expect useful TGM forming at 1200 W.

---

## 7. The 130 W CO2 laser on metal

- Bare metals absorb only about 2% at 10.6 µm, and a graphite coating raises the overall coupling to 60 to 80%
  **[text]** (Edwardson et al. 2010). Every CO2 forming study here used one.
- For low-power lasers the spot has to be about the size of the sheet thickness, which is why work below 100 W is
  on thin sheet and foil **[text]** (Bachmann et al.).
- For scale, published CO2 conditions on thicker sheet are 500 W for 2 mm AA5251, 760 W for 1.5 mm mild steel and
  900 W for 1.4 mm Ti-6Al-4V **[text]** (Edwardson et al. 2010): 4 to 7 times your CO2 power.
- Published anchor **[text]** (Lubiano et al.): 0.5 mm sheet, 80 W, 10 mm/s, beam focused to 0.35 mm, colloidal
  graphite spray, nitrogen cooling between scans. About 2° per pass on stainless, mild steel and aluminium. Their
  angle-versus-scans plots run to 40 to 60° over 15 to 30 scans **[fig]**. Higher power gave more angle; aluminium was
  the most sensitive to power and stainless the least.
- Starting point for your laser **[calc]**: 0.5 mm sheet, graphite coated, focused or slightly defocused, 80 to
  100 W at 10 to 15 mm/s. For 0.8 to 1 mm, drop to about 4 to 6 mm/s at full power and expect a smaller angle.
- A raster-pattern approach with a 60 W CO2 laser has been used to put curvature, not just a fold, into thin 302
  stainless **[text]** (Laser Focus World).

---

## 8. Plastics (mainly the 130 W CO2 laser)

### 8.1 What the literature actually contains

I searched specifically for laser forming of PMMA, polycarbonate, PVC, polypropylene, PET, ABS and nylon and found
**no accessible peer-reviewed bend-angle data for ordinary thermoplastic sheet**. The 2020 review by Bachmann, Dickey
and Lazarus agrees that "polymer laser forming remains relatively rare" and cites only two studies, both on HDPE
(section 8.6). What exists:

1. **Gravity folding of acrylic with a defocused cutter** (LaserOrigami, a human-computer-interaction paper).
2. **Self-folding of pre-strained polystyrene** ("shrink film"), which is a shrink-driven process.
3. Hobbyist reports repeating the acrylic method.
4. Cutting and welding studies, which give useful optical and thermal properties.
5. Two Japanese studies of HDPE formed with a Nd:YAG laser and a black coating, known to me only through the review.

### 8.2 Acrylic by gravity folding

LaserOrigami **[text]** (Mueller, Kruck, Baudisch 2013):

| Item | Value |
|---|---|
| Machine | Universal PLS6.150D, 2.0 inch lens |
| Material | 1.5 mm acrylic |
| Defocus | Table lowered 50 mm |
| Bend setting | 30% power, 40% speed |
| Passes | 40 back-and-forth passes across each bend line; 6 across each inflection point of a "suspender" |
| Cut setting for comparison | 100% power, 9.4% speed, in focus |
| Result | 90° under gravity; 110° with the sheet tilted 20°; more with a servo rotating the part |

Their stated limits: only materials that soften when heated; long bends cool faster than the laser can heat them;
thickness is limited by laser power. The machine's percent settings cannot be converted to watts and mm/s from the
paper.

Hobbyist reports **[comm]** (collected on a Fab Academy page; machines and wattages mostly not stated):

| Thickness | Defocus | Passes | Power | Speed | Outcome |
|---|---|---|---|---|---|
| 2 mm | 45 mm | 17 | 40 | 600 mm/s (21%) | Bent, but fragile |
| 3 mm | "40 pts" | 20 | 90% | 7% | Failed: cut through |
| 3 mm | "60 pts" | 18 | 30% | 30% | Bent |
| 2.5 mm | 60 to 70 mm | 20 | 95% | 5% | Failed |
| 2 mm extruded | 50 mm | not stated | 30% | 30% | No effect |
| 2 mm extruded | not stated | 40 | 80% | 21% | Bent, but "too weak from all the heat" |

Tips from the same sources **[comm]**: extruded acrylic bends more readily than cast; thinner is easier; heat the
inside face of the bend; use a very low pulse frequency to avoid frosting clear sheet; the bend relies on the
flap's own weight, so small flaps will not fold without a jig; results drift with ambient conditions.

The pattern in the failures is slow speed with high power: the surface burns before the core softens.

### 8.3 Why acrylic needs many fast passes [calc]

CO2 light is absorbed in roughly the first tenth of a millimetre of polymer (section 8.5), and heat then has to
conduct inward. Using textbook PMMA values (diffusivity about 0.11 mm²/s, density 1.18 g/cm³, specific heat about
1.5 J/g·K), the time for heat to even out through the thickness is about thickness squared over diffusivity:

| Thickness | Equalisation time | Energy to raise a 6 mm wide band by 140 K |
|---|---|---|
| 1.5 mm | about 20 s | about 2.2 J per mm of bend |
| 3 mm | about 80 s | about 4.4 J per mm of bend |
| 5 mm | about 230 s | about 7.3 J per mm of bend |

So a 100 mm bend in 3 mm acrylic needs on the order of 450 J delivered over a minute or more, plus losses. More
power does not shorten this; it only overheats the skin.

Starting point for your 130 W tube **[calc]**:

- Defocus until the spot is 2 to 3 times the sheet thickness (measure it on scrap).
- 10 to 20% power (roughly 13 to 26 W), 100 to 300 mm/s, continuous back-and-forth along the bend line.
- 1.5 mm: 20 to 40 passes. 3 mm: 40 to 100 passes. Stop as soon as the flap begins to sag.
- Air assist low or off so it does not cool the surface, but then watch for flame; acrylic vapour is flammable.
- Above about 3 mm, heat from both faces or accept a very long cycle.
- Aim for a core temperature in the forming range (150 to 175 °C for acrylic) without bubbling the surface.

### 8.4 Pre-strained polystyrene

Abdulhafez, Line, Bedewy 2021 **[text]**. Material: 0.3 mm black bi-axially pre-strained polystyrene film that
shrinks about 55% above its glass transition. Laser: 35 W CO2, 1.5 inch lens, beam defocused to a 1 mm spot,
rastered along the fold.

| Finding | Value |
|---|---|
| Mechanism | Surface heated above glass transition shrinks more than the back, folding **toward** the laser |
| Tested range | 0.1 to 28 W, 107 to 508 mm/s, 1 to 10 passes |
| Nine passes, air assist on | Folding began at 1.4 to 2 W depending on speed; at the slowest speed the angle fell again above about 3 W from over-heating |
| Nine passes, air assist off | Folding began at 0.1 W at 107 mm/s; angle fell above 1.5 W (107 mm/s) and 3.5 W (245 mm/s); 90° reached at 5 W at the highest speed |
| Passes at 350 mm/s, air on | 2.4 W: nothing below 5 passes, about 8° at best. 5.8 W: folding from the second pass, up to about 90° |
| Single pass | No folding below 8 W or below an average fluence of 5.2 J/cm². At 250 mm/s: peak 25° at 13 J/cm², none above 17 J/cm². At 340 mm/s: 37° at 12 J/cm² |
| Failure mode | Too much fluence gives distorted, flowed or cut hinges |

The laser head blocks further folding at about 90° because the flap rises into the beam path.

### 8.5 Polymer properties relevant to CO2 heating

Optical and thermal data **[text]** (CO2 laser thin-film processing paper, PMC9460366, Table 1):

| Polymer | Glass transition (°C) | Melting (°C) | Decomposition (°C) | Absorption at 10.6 µm (1/cm) | 1/e depth [calc] |
|---|---|---|---|---|---|
| PP | −3 | 164 | 459 | 30 | 0.33 mm |
| PET | 67 | 250 | 420 | 110 | 0.09 mm |
| PS | 97 | none | 413 | 93 | 0.11 mm |
| PTFE | 31 | 327 | 540 | 50 | 0.20 mm |

Absorption length at 10.6 µm measured on PS, PET and two nylons is 0.06 to 0.2 mm and changes with temperature:
it rises for PS and the nylons and falls for PET **[text]** (Keller et al. 1998). PMMA absorptance at 10.6 µm is
about 0.92 **[abs]**; one study notes that published PMMA absorption coefficients are unreliable **[abs]**.

Thermoforming temperature ranges **[abs]** (Formech and Spartech guides; the two disagree in places):

| Material | Forming range |
|---|---|
| Acrylic (PMMA), cast or extruded | 150 to 175 °C |
| Polycarbonate | 170 to 220 °C; must be dried first |
| PETG | 120 to 160 °C (one guide) or 166 to 193 °C (another) |
| ABS | 150 to 200 °C |
| HIPS (polystyrene) | 130 to 180 °C |
| Polypropylene | 150 to 180 °C; narrow window |
| HDPE | 166 to 204 °C; narrow window, high shrinkage |

Suitability under a CO2 laser **[comm]** (makerspace and vendor safety lists):

| Material | Status |
|---|---|
| Acrylic | Best behaved |
| PETG | Generally listed as acceptable |
| PVC, vinyl | **Never.** Releases hydrogen chloride, toxic and corrosive to the machine |
| Polycarbonate | Usually forbidden for cutting: melts, discolours, heavy soot. Absorbs 10.6 µm poorly, so energy scatters inside the sheet **[abs]** (Novanta) |
| ABS | Commonly on forbidden lists (fumes, melting) |
| HDPE, PP | Often listed as poor; melt rather than vaporise. PP and PE have been laser *processed* in research, so gentle heating may be feasible |

For forming, the laser only has to warm the sheet, not cut it, so some "do not cut" plastics might form acceptably
at low power. The PVC exclusion still applies at any power. I found no data either way for polycarbonate forming.

### 8.6 HDPE with a 1 µm laser and a black coating

From the Bachmann, Dickey, Lazarus review **[text]**, describing Okamoto et al. 2000 and 2004, which I have not
seen. This passage of the PDF was scrambled, so the points below are my reading of it:

- HDPE transmits the Nd:YAG wavelength well, so the laser energy was absorbed in a resin-based black coating
  applied to the surface.
- Power was kept low and speed high, so that bending happened by the temperature gradient mechanism.
- **Coating on the laser side:** the sheet bent toward the laser.
- **Coating on the far side, same settings:** the sheet reliably bent **away** from the laser, because the beam
  passed through the plastic and heated the underside.
- The review gives no powers, speeds, thicknesses or angles.

Why it matters here **[calc]**: your fiber laser is at nearly the same wavelength, and many uncoloured plastics
transmit 1 µm light. A black line on one face would then set both where the heat goes and which way the sheet
bends, without flipping the part. This is thermal-stress bending, so expect small angles per pass, unlike gravity
folding. I have no parameters for it, and a 1200 W source at its minimum stable power may still be far too much
for thin plastic, so it would need a large spot and high speed. Untested, and I have not checked which of your
plastics actually transmit at 1070 nm.

---

## 9. Suggested first experiments

1. **Spot size versus head height** for both lasers, on scrap. Everything else depends on it.
2. **Replicate Nikolov on 1 mm 304**: 50 mm wide coupon, 3 mm spot, 50 mm/s, dark-marked line. Step power from 250 W
   up in 50 W steps, one pass each on fresh coupons, full cooling. Record angle and surface appearance. This gives
   your threshold and melt limit in an afternoon.
3. **Bare versus marked** at the best power from step 2, to measure the absorptivity ratio on your machine.
4. **Thirty-pass run** at one setting with full cooling, logging angle after every pass. This gives the fall-off
   curve your closed loop will need.
5. **Dwell sweep**: repeat with 30 s, 10 s and 3.5 s dwell, with and without an air blast.
6. **Mild steel 1.5 mm** at the Griffiths-equivalent setting, to check the scaling method before trusting the rest
   of section 6.
7. **Acrylic**: 1.5 mm extruded, LaserOrigami-style, before trying 3 mm.
8. **Aluminium 1.6 mm**, bare, small spot, 10 mm/s: 200 W, then 500 W, to reproduce the published no-melt and
   faint-remelt results before going higher. Check back-reflection limits first.
9. **Coating-loss check**: repeat the thirty-pass run and re-darken the line at pass 15, to separate coating loss
   from hardening and thickening.

Keep coupon width, clamp position and distance from the bend line to the free edge constant; the angle depends on
all three.

---

## 10. Sources

### Read in full

- Lubiano, Ramos, Magee. "Laser Bending of Thin Metal Sheets by Means of a Low Power CO2 Laser." Solid Freeform
  Fabrication Symposium, 2000. http://utw10945.utweb.utexas.edu/Manuscripts/2000/2000-64-Lubiano.pdf
- Nikolov, Thomsen, Kristiansen. "A Laser Forming Study on Time and Energy Efficiency." IOP Conf. Ser.: Mater. Sci.
  Eng. 1296 (2023) 012041. https://vbn.aau.dk/ws/files/753876296/Nikolov_2023_IOP_Conf._Ser._Mater._Sci._Eng._1296_012041.pdf
- Griffiths. "Modelling of laser forming at macro and micro scales." PhD thesis, University of Liverpool, 2012.
  https://livrepository.liverpool.ac.uk/9633/ (file also at https://ndownloader.figshare.com/files/42749257)
- Kügler, Vollertsen. "Consideration of Absorption Coefficient Changes in Numerical Simulations of Laser Forming."
  Advanced Technologies and Materials 44(1), 2019. https://sp.ftn.uns.ac.rs/index.php/atm/article/download/561/637
- Zhang et al. "Effects of Laser Scanning Strategy on Bending Behavior and Microstructure of DP980 Steel." Materials
  17 (2024) 2415. https://pmc.ncbi.nlm.nih.gov/articles/PMC11123019/
- Zhang et al. "Effects of Laser Forming on the Mechanical Properties and Microstructure of DP980 Steel." Materials
  2022. https://pmc.ncbi.nlm.nih.gov/articles/PMC9654338/
- UC Chile group (Celentano and co-authors). "Numerical Simulation and Experimental Validation of Sheet Laser
  Forming Processes Using General Scanning Paths." Materials 2018. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6073934/
- Cheng, Birnbaum, Yao. "Laser Forming of Complex Structures." International Workshop on Thermal Forming, 2005.
  http://www.columbia.edu/~yly1/PDFs3/IWOTE-Yao.pdf
- Hoseinpour Gollo, Moslemi Naeini, Mostafa Arab. "Experimental and Numerical Investigation on Laser Bending
  Process." JCARME 1(1), 2011. https://jcarme.sru.ac.ir/article_5_627b773f6460abbf5a6f9ccfe0916c61.pdf
- Roohi et al. "Effects of temperature gradient magnitude on bending angle in laser forming process of aluminium
  alloy sheets." JCARME 5(2), 2016. https://jcarme.sru.ac.ir/article_423_96af65dd3a06c6c26d177d669c8b5084.pdf
- Safari, Alves de Sousa, Joudaki. "Recent Advances in the Laser Forming Process: A Review." Metals 10 (2020) 1472.
  https://pdfs.semanticscholar.org/2287/685dfcc92fc165edfa68b215f3c97ddf3399.pdf
- "Response of Ti microstructure in mechanical and laser forming processes." J. Mater. Sci. 2018.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC6428275/
- Hao, Guan, Peraza Hernandez, Lien. "Planning Folding Motion with Simulation in the Loop Using Laser Forming
  Origami." arXiv:2011.10508. https://arxiv.org/pdf/2011.10508
- Yan, Sathya et al. "Fibercuit." UIST 2022. https://arxiv.org/pdf/2208.08502
- Silve. "Laser forming: non-contact metal bending offers silversmithing potential." 2006.
  https://bura.brunel.ac.uk/bitstream/2438/1738/1/Laser%20forming%20-%20non-contact%20metal%20bending%20offers%20silversmithing%20potential.pdf
- "Touchless forge." Laser Focus World. https://laserfocusworld.com/industrial-laser-solutions/article/14216210/touchless-forge
- Mueller, Kruck, Baudisch. "LaserOrigami: Laser-Cutting 3D Objects." CHI 2013.
  http://groups.csail.mit.edu/hcie/files/research-projects/laserorigami/2013-chi-laserorigami-paper.pdf
- Abdulhafez, Line, Bedewy. "Sequential Self-Folding of Shape Memory Polymer Sheets by Laser Rastering Toward
  Origami-Based Manufacturing." J. Manuf. Sci. Eng. 143(9), 2021. https://par.nsf.gov/servlets/purl/10275711
- Polymer thin-film processing with a CO2 laser (property table). https://pmc.ncbi.nlm.nih.gov/articles/PMC9460366/
- Keller, Pfeifer, Su, Eyerer. "Temperature Dependent Optical Properties of Polymers as a Basis for Laser Process
  Modeling." SFF Symposium 1998. https://utw10945.utweb.utexas.edu/Manuscripts/1998/1998-62-Keller.pdf
- Edwardson, Griffiths, Dearden, Watkins. "Temperature Gradient Mechanism: Overview of the Multiple Pass Controlling
  Factors." Physics Procedia 5 (2010) 53-63. (Not redistributed here.)
  https://doi.org/10.1016/j.phpro.2010.08.122
- Siqueira, Carvalho, Kam, Riva, Lima. "Non-contact sheet forming using lasers applied to a high strength aluminum
  alloy." J. Mater. Res. Technol. 5(3), 2016, 275-281. (Not redistributed here.) https://doi.org/10.1016/j.jmrt.2016.02.002
- Bachmann, Dickey, Lazarus. "Making Light Work of Metal Bending: Laser Forming in Rapid Prototyping." Quantum Beam
  Sci. 4(4), 2020, 44. (Not redistributed here.) Parts of this PDF extract as scrambled
  text. https://www.mdpi.com/2412-382X/4/4/44
- Fab Academy student page with the acrylic bending log.
  https://fabacademy.org/2025/labs/kamakura/students/midori-kurokawa/How-to%E3%83%BB%E3%83%BB%E3%83%BB/17/

### Abstract or summary only (worth fetching by hand)

Highest value for this project first:

- Okamoto, Uno, Ohta, Shibata, Kubota, Namba. "Study on Precision Laser Forming of Plastic with YAG Laser." J. Jpn.
  Soc. Precis. Eng. 66 (2000) 891-895. The main lead for plastics.
- Okamoto, Miyamoto, Uno, Takenaka. "Deformation characteristics of plastics in YAG laser forming." Fifth
  International Symposium on Laser Precision Microfabrication, 2004 (SPIE proceedings).
- Lazarus, Bedair, Smith. "Origami Inductors: Rapid Folding of 3-D Coils on a Laser Cutter." IEEE Electron Device
  Lett. 39 (2018) 1046-1049. Copper on a laser cutter, 150 passes for 90°.
- Watkins et al. "Microstructure and microhardness study of laser bent Al-2024-T3." J. Laser Appl. 13(1), 2001,
  32-40. Probably the source of the 0.8 mm AA2024 figures.
- Thomson, Pridham. "Controlled laser forming for rapid prototyping." Rapid Prototyping J. 3 (1997) 137-143. The
  first closed-loop system.
- Kügler, Vollertsen. "Determining Absorptivity Variations of Multiple Laser Beam Treatments of Stainless Steel
  Sheets." J. Manuf. Mater. Process. 2 (2018) 84. Open access.
- Lambiase, Di Ilio, Paoletti. "An experimental investigation on passive water cooling in laser forming process."
  Int. J. Adv. Manuf. Technol. 64 (2013) 829-840.
- Li, Yao. "Buckling based laser forming process: Concave or convex." ICALEO 2000. Controlling bend direction.
- Arnet, Vollertsen. "Extending Laser Bending for the Generation of Convex Shapes." Proc. IMechE Part B 209 (1995)
  433-442.
- Lazarus, Smith. "Laser Forming for Complex 3D Folding." Adv. Mater. Technol. 2017.
  https://doi.org/10.1002/admt.201700109
- Yadav, Yadav, Kant. "Experimental study on laser bending of mild steel with buckling mechanism." Optics and Laser
  Technology 167 (2023). Uses a fiber laser cutting machine. https://doi.org/10.1016/j.optlastec.2023.109803
- Edwardson et al. "Geometrical influences on multi-pass laser forming." J. Phys. D 39 (2006).
  https://doi.org/10.1088/0022-3727/39/2/021
- Edwardson et al. "Key factors influencing the bend per pass in laser forming." ICALEO 2007.
  https://pubs.aip.org/lia/icaleo/proceedings-abstract/ICALEO2007/2007/P506/829566
- Raza, Datta, Gopinath, Saha. Melt-assisted forming of 304L with a 2 kW fiber laser. Optics and Laser Technology
  135 (2021). https://doi.org/10.1016/j.optlastec.2020.106718
- Yadav, Kant. "Mechanical behaviour of mild steel during multi-scan laser bending with forced cooling."
  https://www.sciencedirect.com/science/article/abs/pii/S0030399223013105
- Ahemad, Palani, Joshi. Multiple bending of 4 and 8 mm mild steel with a 2 kW fiber laser.
  https://doi.org/10.1177/25165984241312738
- Hamid et al. Ti-6Al-4V with a CW fiber laser. https://link.springer.com/article/10.1007/s43452-022-00426-4
- Majumdar, Nath, Manna. "Studies on laser bending of stainless steel." 2004. https://repository.ias.ac.in/18738
- Lambiase et al. Productivity and cooling in multi-pass forming of 304 with a diode laser.
  https://ricerca.univaq.it/handle/11697/91300
- Thomsen et al. "Influence of cooling on edge effects in laser forming." Procedia CIRP 2018.
  https://vbn.aau.dk/da/publications/ba32a8c3-3fa6-4447-b713-fbf51403334c
- Kant, Joshi. Laser bending of magnesium M1A (thesis). https://gyan.iitg.ac.in/handle/123456789/892
- Kazemi Ghouhaki et al. St12 optimisation, 2025. https://doi.org/10.1177/09544062251341768
- UC Chile absorptance studies. https://ing.uc.cl/?p=48606 and https://ing.uc.cl/?p=48692
- Kim, Na. "Feedback control for 2D free curve laser forming." Optics and Laser Technology 2005.
  https://scholar.xjtu.edu.cn/en/publications/feedback-control-for-2d-free-curve-laser-forming/
- Edwardson et al. "Developments towards controlled three-dimensional laser forming of continuous surfaces." J.
  Laser Appl. 2005. https://researchportal.hw.ac.uk/en/publications/developments-towards-controlled-three-dimensional-laser-forming-o/
- 2025 review: "Laser forming technology: a comprehensive review of mechanisms, process optimization, and
  industrial applications." https://link.springer.com/article/10.1007/s12289-025-01943-2
- Thermoforming guides: https://www.spartech.com/media/tds/Spartech-Thermoforming-Information.pdf and
  https://digilab.uma.es/pdf/formech_PDF/Technical-Newsletter-3-Popular-materials-applications.pdf
- Novanta polycarbonate whitepaper.
  https://novantaphotonics.com/wp-content/uploads/2021/12/NOVT_Whitepaper_Polycarbonate_Processing.pdf
- Laser-safe material lists: https://wiki.acemakerspace.org/?p=7748 and
  https://support.flux3dp.com/hc/en-us/articles/4405448254095-Hazardous-Materials

### Not obtained

- Vollertsen's original model papers (1993 CIRP Annals; 1994 Lasers in Engineering; 1995 buckling model), which
  would confirm the two-layer formula first-hand (Edwardson et al. quote it with a factor of 3) and give the
  buckling-mechanism formula.
- Edwardson's 2004 Liverpool thesis, the standard reference for 2D and 3D forming of mild steel, AA2024 and
  Ti-6Al-4V.
- Cheng and Yao, "Cooling effects in multiscan laser forming" (2001), and Li and Yao, "Laser forming with constant
  line energy" (2001).
