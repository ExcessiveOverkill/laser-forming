"""Visualize bend-angle measurements from bend_calculator.py."""
import os
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

import bend_calculator as bc

HERE = os.path.dirname(os.path.abspath(__file__))
DATASETS = {
    "Baseline": bc.measured_baseline_1mm_SS_widths,
    "5 s cooldown": bc.measured_5s_cooldown_1mm_SS_widths,
}

# Width is an ordered magnitude -> one hue, light to dark.
cmap = LinearSegmentedColormap.from_list("w", ["#9ecae1", "#08306b"])
widths = sorted(bc.measured_baseline_1mm_SS_widths)
color = {w: cmap(i / (len(widths) - 1)) for i, w in enumerate(widths)}
passes = sorted(bc.measured_baseline_1mm_SS_widths[widths[0]])


def series(d, w):
    return np.array([d[w][p] for p in passes])


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(alpha=0.25, lw=0.6)
    ax.set_xscale("log", base=2)
    ax.set_xticks(passes)
    ax.set_xticklabels(passes)
    ax.minorticks_off()


# 1) Angle vs passes, one panel per dataset, shared y-axis
fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
for ax, (name, d) in zip(axes, DATASETS.items()):
    for w in widths:
        ax.plot(passes, series(d, w), marker="o", ms=5, lw=2, color=color[w], label=f"{w} mm")
    style(ax)
    ax.set_title(name)
    ax.set_xlabel("Passes")
axes[0].set_ylabel("Bend angle (°)")
axes[1].legend(title="Width", frameon=False, loc="upper left")
fig.suptitle("Bend angle vs. passes by sample width (1 mm SS)")
fig.tight_layout()
fig.savefig(os.path.join(HERE, "bend_angle_vs_passes.png"), dpi=150)

# 2) Angle vs width, one line per pass count
pcmap = LinearSegmentedColormap.from_list("p", ["#fcbba1", "#67000d"])
fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
for ax, (name, d) in zip(axes, DATASETS.items()):
    for i, p in enumerate(passes):
        ax.plot(widths, [d[w][p] for w in widths], marker="o", ms=5, lw=2,
                color=pcmap(i / (len(passes) - 1)), label=str(p))
    style(ax)
    ax.set_xticks(widths)
    ax.set_xticklabels(widths)
    ax.set_title(name)
    ax.set_xlabel("Width (mm)")
axes[0].set_ylabel("Bend angle (°)")
axes[1].legend(title="Passes", frameon=False, loc="upper left", ncol=2)
fig.suptitle("Bend angle vs. width by pass count")
fig.tight_layout()
fig.savefig(os.path.join(HERE, "bend_angle_vs_width.png"), dpi=150)

# 3) Heatmaps + difference (cooldown - baseline)
mats = {n: np.array([series(d, w) for w in widths]) for n, d in DATASETS.items()}
diff = mats["5 s cooldown"] - mats["Baseline"]
fig, axes = plt.subplots(1, 3, figsize=(16, 5))
vmax = max(m.max() for m in mats.values())
panels = [(n, m, "Blues", 0, vmax) for n, m in mats.items()]
dm = np.abs(diff).max()
panels.append(("Difference (cooldown − baseline)", diff, "RdBu_r", -dm, dm))
for ax, (title, m, cm, lo, hi) in zip(axes, panels):
    im = ax.imshow(m, cmap=cm, vmin=lo, vmax=hi, aspect="auto")
    ax.set_xticks(range(len(passes)), passes)
    ax.set_yticks(range(len(widths)), widths)
    ax.set_xlabel("Passes")
    ax.set_ylabel("Width (mm)")
    ax.set_title(title)
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m[i, j]
            dark = abs(v - (lo + hi) / 2) > (hi - lo) * 0.3 if cm == "RdBu_r" else v > hi * 0.55
            ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=8,
                    color="white" if dark else "black")
    fig.colorbar(im, ax=ax, label="°")
fig.tight_layout()
fig.savefig(os.path.join(HERE, "bend_angle_heatmaps.png"), dpi=150)

# 4) Saturation: angle per pass (efficiency) at each width, both datasets
fig, ax = plt.subplots(figsize=(7, 5))
for name, ls in zip(DATASETS, ("-", "--")):
    d = DATASETS[name]
    ax.plot(widths, [d[w][128] for w in widths], ls, marker="o", lw=2, color="#08306b",
            label=f"{name}")
ax.axhline(100, color="gray", lw=0.8, ls=":")
ax.set_xscale("log", base=2)
ax.set_xticks(widths)
ax.set_xticklabels(widths)
ax.minorticks_off()
ax.set_xlabel("Width (mm)")
ax.set_ylabel("Bend angle at 128 passes (°)")
ax.set_title("Saturation near ~100° at 128 passes")
ax.grid(alpha=0.25, lw=0.6)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(os.path.join(HERE, "bend_angle_saturation.png"), dpi=150)

if os.environ.get("SHOW"):
    plt.show()
