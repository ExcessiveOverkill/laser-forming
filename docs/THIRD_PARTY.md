# Third-party material (not included)

This repository contains only our own work and notes. The following are needed or referenced but are copyrighted by
others, so they are **not** distributed here (and `.gitignore` blocks accidental commits of them).

## Vendor software

| What | Notes |
|---|---|
| **Mlaser v0.0.1.51 Beta** (a GWeike rebrand of **NexCut**, controller by **Au3tech**) | The Windows software that opens `.chf`/`.aut` files and drives the machine. Native 32-bit MFC application. Comes from your machine vendor; ask them for the installer. The folder we worked from was named `C260608-1201\Mlaser-v0.0.1.51_Beta\`. |
| Vendor cutting-parameter library | XML layer settings for CO2 and 1200 W fiber (metals, acrylic, wood). Ships with the vendor package. |
| **MCC100-X1 / NexCut X1 Motion Control System User Manual V1.1** | Vendor PDF. Source of the facts in [MACHINE_NOTES.md](MACHINE_NOTES.md) tagged "from manual". |

Some things to know about the vendor package, found while inspecting it ([MACHINE_NOTES.md](MACHINE_NOTES.md)):
if enabled it can contact a vendor monitoring server (`ipAdd.ini`, `File\sources.txt`), and its controller
protocol is unauthenticated. Keep it on an isolated network.

## Papers used in the research notes

[laser_forming/LASER_FORMING_RESEARCH.md](../laser_forming/LASER_FORMING_RESEARCH.md) was written after reading these.
Get them from your library or the publisher:

* Edwardson, Griffiths, Dearden, Watkins. *Temperature Gradient Mechanism: Overview of the Multiple Pass Controlling Factors.*
  Physics Procedia 5 (2010) 53-63. https://doi.org/10.1016/j.phpro.2010.08.122
* Siqueira, Carvalho, Kam, Riva, Lima. *Non-contact sheet forming using lasers applied to a high strength aluminum alloy.*
  J. Mater. Res. Technol. 5(3), 2016, 275-281. https://doi.org/10.1016/j.jmrt.2016.02.002
* Bachmann, Dickey, Lazarus. *Making Light Work of Metal Bending: Laser Forming in Rapid Prototyping.*
  Quantum Beam Sci. 4(4), 2020, 44. https://www.mdpi.com/2412-382X/4/4/44 (open access)

## Python packages

`numpy`, `scipy`, `scikit-image`, `opencv-python-headless`, `pillow`, `tifffile`, `matplotlib`, each under its own
license. The CAM app itself uses only the Python standard library. The UI uses the Roboto fonts from Google Fonts when
online, and follows the [EO style guide](https://github.com/ExcessiveOverkill/eo-style-guide).

## Trademarks

Mlaser, NexCut, Au3tech, GWeike, Raycus and other names are trademarks of their owners. This project is independent
and not affiliated with them.

## Files in this repo that came from the vendor software

`machine/laser software parameters.xml` is a parameter dump from our own machine, and the `*.xml` files in
`laser_forming/` are layer settings we exported after editing. They contain vendor parameter names. The controller's
parameter/advanced-menu password (3721 on our machine) is mentioned in
[MACHINE_NOTES.md](MACHINE_NOTES.md); change it on your own machine.
