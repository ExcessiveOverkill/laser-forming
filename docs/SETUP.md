# Setup

## What you need

| Item | Needed for | Notes |
|---|---|---|
| Python 3.10 or newer | everything | 3.12 tested |
| A web browser | CAM app | any modern one; the page uses Google Fonts if online and falls back to system fonts offline |
| A flatbed scanner (1200 dpi) | bend analyzer only | our own coupon scans (about 140 MB) are not in the repo |
| `numpy`, `scipy`, `scikit-image`, `opencv-python-headless`, `pillow`, `tifffile`, `matplotlib` | bend analyzer and plots only | `requirements.txt` |
| Mlaser / NexCut v0.0.1.51 Beta | running the generated jobs | **not included**, see [THIRD_PARTY.md](THIRD_PARTY.md) |
| A laser cutter with an Au3tech NexCut X1 / MCC100 controller | actually forming | what this was built on, see [MACHINE_NOTES.md](MACHINE_NOTES.md) |

You can use the CAM app and read all the docs without any machine.

## 1. Get the code

```bash
git clone https://github.com/<you>/laser-forming.git
cd laser-forming
```

## 2. Run the CAM app (no install)

```bash
cd python
python laser_forming_app.py            # Windows: py laser_forming_app.py
```

It opens `http://127.0.0.1:8750/`. Check it works first with the built-in tests:

```bash
python laser_forming_app.py --selftest      # should end with "ALL PASSED"
```

Command line options:

| Option | Meaning |
|---|---|
| `part.dxf` | open this DXF at startup |
| `--port N` | listen on port N (default 8750) |
| `--host ADDR` | bind address. Default `0.0.0.0` (every interface) |
| `--no-browser` | do not open a browser tab |
| `--selftest` | run the built-in checks and exit |

### Network and firewall

By default the app listens on **all network interfaces** so you can open it from another PC on the shop network
(it prints the address at startup). There is **no login**. On Windows the first run asks for a firewall exception:
allow *private* networks only. On any network you do not fully trust, run with `--host 127.0.0.1`.

## 3. Install the analysis tools (optional)

Needed only for `bend_analyzer.py` and `plot_bend_data.py`. Use a virtual environment:

```bash
# from the repo root
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

Check the imports:

```bash
cd python
python bend_analyzer.py --help
```

The analyzer needs your own scan of bent test strips (our coupon scans are not in the repo). See
[USAGE.md](USAGE.md#bend-analyzer) for details. Results from our scans are in `python/out/*_angles.csv`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Address already in use` | another copy is running; use `--port 8751` |
| Other PCs cannot open the page | firewall; allow Python on the private network; check the printed address |
| `ModuleNotFoundError: cv2` (or numpy, skimage...) | activate the venv and `pip install -r requirements.txt` |
| Page is missing icons or fonts | no internet; harmless |
| Warning that a bend width is out of range | the calculator only knows 2 to 64 mm strips; the app clamps the width and warns. Set passes/lines manually in the bend's overrides |
