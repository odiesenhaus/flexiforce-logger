"""
make_elements.py
-----------------
Makes the three panels of a publication figure for one set of gripper tests,
sized to a double-column journal figure (183 mm wide), as 600 DPI PNGs that
render.tsx then composes into one PDF:

    A  total grip force per finger set, split by side
    B  force map of every finger set
    C  force along each side's arc, one small panel per finger set

    python paper_figures/make_elements.py "Test 2 - Recalibrated Sensors" --calibration calibration.json
    python paper_figures/make_elements.py "Test 1 - Uncalibrated Center"

The numbers come from compare_tests.py, so they match its CSVs exactly.
"""

import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import compare_tests as ct  # noqa: E402  (after the path tweak)
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

WIDTH_IN = 7.0  # leaves a little margin inside the 183 mm (7.2 in) figure
DPI = 600

# Okabe-Ito blue and vermillion: readable with every common type of color blindness
SIDE_COLORS = {"Side A": "#0072B2", "Side B": "#D55E00"}
INK, MUTED, AXIS = "#000000", "#4d4d4d", "#333333"
# viridis, which is perceptually even and colorblind-safe, for force magnitude
FORCE_CMAP = plt.get_cmap("viridis")

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 8,
    "axes.titlesize": 8,
    "axes.labelsize": 8,
    "axes.linewidth": 0.6,
    "axes.edgecolor": AXIS,
    "axes.labelcolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": False,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.major.size": 2.5,
    "ytick.major.size": 2.5,
    "xtick.minor.size": 1.5,
    "xtick.color": AXIS,
    "ytick.color": AXIS,
    "legend.frameon": False,
    "legend.fontsize": 7,
    "lines.linewidth": 1.2,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
})


def save(fig, out_dir, name):
    path = os.path.join(out_dir, name)
    fig.savefig(path, dpi=DPI, transparent=True)
    plt.close(fig)
    return path


def panel_totals(per_test, out_dir):
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 2.05))
    fig.subplots_adjust(left=0.075, right=0.995, top=0.93, bottom=0.13)
    x = list(range(len(per_test)))
    width = 0.55
    ax.bar(x, per_test.side_a_mean_N, width, color=SIDE_COLORS["Side A"], label="Side A", zorder=2)
    ax.bar(x, per_test.side_b_mean_N, width, bottom=per_test.side_a_mean_N, color=SIDE_COLORS["Side B"],
           label="Side B", edgecolor="white", linewidth=0.8, zorder=2)
    ax.errorbar(x, per_test.total_mean_N, yerr=per_test.total_sd_N, fmt="none", ecolor=INK, elinewidth=0.8,
                capsize=2.5, capthick=0.8, zorder=3)
    for i, row in per_test.iterrows():
        offsets = [0.34 + 0.055 * k for k in range(len(row.trial_totals_N))]
        ax.scatter([i + o for o in offsets], row.trial_totals_N, s=6, color=MUTED, linewidths=0, zorder=3,
                   label="Individual trial" if i == 0 else None)
        label = f"{'≥' if row.any_saturated else ''}{row.total_mean_N:.1f}"
        ax.text(i, row.total_mean_N + row.total_sd_N + 0.015 * ax.get_ylim()[1], label,
                ha="center", va="bottom", fontsize=7, color=INK)
    top = max((per_test.total_mean_N + per_test.total_sd_N).max(), max(max(t) for t in per_test.trial_totals_N))
    ax.set_ylim(0, top * 1.2)
    # place the value labels again now that the final y range is known
    for text in list(ax.texts):
        text.remove()
    for i, row in per_test.iterrows():
        label = f"{'≥' if row.any_saturated else ''}{row.total_mean_N:.1f}"
        ax.text(i, row.total_mean_N + row.total_sd_N + top * 0.025, label, ha="center", va="bottom",
                fontsize=7, color=INK)
    ax.set_xticks(x, per_test.test)
    ax.set_xlim(-0.6, len(x) - 0.25)
    ax.set_ylabel("Total grip force (N)")
    ax.tick_params(axis="x", length=0)
    ax.legend(ncol=3, loc="upper left", handlelength=1.2, columnspacing=1.2, borderaxespad=0.1)
    return save(fig, out_dir, "panel_a.png")


def panel_maps(per_sensor, per_test, out_dir):
    tests = list(per_test.test)
    vmax = max(0.5, math.ceil(per_sensor.net_mean_N.max() * 2) / 2)
    fig = plt.figure(figsize=(WIDTH_IN, 2.15))
    left, right, gap = 0.06, 0.885, 0.012
    cell_w = (right - left - gap * (len(tests) - 1)) / len(tests)
    for k, name in enumerate(tests):
        ax = fig.add_axes([left + k * (cell_w + gap), 0.1, cell_w, 0.78])
        data = per_sensor[per_sensor.test == name].set_index("channel")
        for col, channels in enumerate(ct.SIDES.values()):
            for row, ch in enumerate(channels):
                r = data.loc[ch]
                value = max(0.0, r.net_mean_N)
                color = FORCE_CMAP(value / vmax)
                ax.add_patch(Rectangle((col, 4 - row), 1, 1, facecolor=color, edgecolor="white", linewidth=0.8))
                luminance = 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]
                ax.text(col + 0.5, 4 - row + 0.5, f"{'≥' if r.saturated_trials else ''}{value:.1f}",
                        ha="center", va="center", fontsize=6.5, color=INK if luminance > 0.5 else "white")
        ax.set_xlim(0, 2)
        ax.set_ylim(0, 5)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_xticks([0.5, 1.5], ["A", "B"])
        ax.tick_params(length=0, pad=2)
        if k == 0:
            ax.set_yticks([4.5, 3.5, 2.5, 1.5, 0.5], ["+1.0", "+0.5", "0", "−0.5", "−1.0"])
            ax.set_ylabel("Arc position (in)", labelpad=2)
        else:
            ax.set_yticks([])
        ax.set_title(name, pad=3)
    cax = fig.add_axes([0.91, 0.1, 0.012, 0.78])
    bar = fig.colorbar(plt.cm.ScalarMappable(cmap=FORCE_CMAP, norm=plt.Normalize(0, vmax)), cax=cax)
    bar.set_label("Net force (N)", labelpad=3)
    bar.outline.set_linewidth(0.5)
    bar.ax.tick_params(labelsize=7, width=0.6, length=2)
    return save(fig, out_dir, "panel_b.png")


def panel_profiles(per_sensor, per_test, out_dir):
    tests = list(per_test.test)
    cols = 4
    rows = math.ceil(len(tests) / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(WIDTH_IN, 1.55 * rows + 0.35), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.075, right=0.995, top=0.94, bottom=0.14, wspace=0.12, hspace=0.42)
    axes = axes.flatten()
    top = (per_sensor.net_mean_N + per_sensor.net_sd_N).max() * 1.08
    for ax, name in zip(axes, tests):
        data = per_sensor[per_sensor.test == name]
        for side, color in SIDE_COLORS.items():
            s = data[data.side == side].sort_values("arc_in")
            ax.errorbar(s.arc_in, s.net_mean_N, yerr=s.net_sd_N, color=color, marker="o", markersize=2.8,
                        linewidth=1.1, elinewidth=0.6, capsize=1.5, capthick=0.6)
            sat = s[s.saturated_trials > 0]
            ax.scatter(sat.arc_in, sat.net_mean_N, s=34, facecolors="none", edgecolors=INK, linewidths=0.7, zorder=4)
        ax.axhline(0, color="#999999", linewidth=0.5, zorder=0)
        ax.set_title(name, loc="left", pad=2)
        ax.set_ylim(-0.3, top)
        ax.set_xlim(1.15, -1.15)  # top of the gripper on the left
        ax.set_xticks([1, 0, -1], ["+1", "0", "−1"])
        ax.set_xticks([0.5, -0.5], minor=True)
    for ax in axes[len(tests):]:
        ax.axis("off")
    if len(tests) < len(axes):
        handles = [Line2D([], [], color=c, marker="o", markersize=2.8, linewidth=1.1, label=s)
                   for s, c in SIDE_COLORS.items()]
        handles.append(Line2D([], [], marker="o", linestyle="none", markerfacecolor="none", markeredgecolor=INK,
                              markersize=5.5, markeredgewidth=0.7, label="Saturated (lower bound)"))
        axes[len(tests)].legend(handles=handles, loc="center", handlelength=1.6)
    fig.supylabel("Net force (N)", x=0.012, fontsize=8)
    fig.supxlabel("Arc position along each side (in, + is up)", y=0.015, fontsize=8)
    # the bottom row's last real panel needs its own tick labels when the grid isn't full
    for ax in axes[len(tests) - cols:len(tests)]:
        ax.xaxis.set_tick_params(labelbottom=True)
    return save(fig, out_dir, "panel_c.png")


def main():
    p = argparse.ArgumentParser(description="Make the panels of a publication figure for one set of gripper tests.")
    p.add_argument("folder", help="Folder with one subfolder per test, as for compare_tests.py")
    p.add_argument("--calibration", default=None, help="Recalculate newtons with this calibration.json")
    p.add_argument("--out", default=None, help="Where to write the panels (default: <folder>/figures/elements)")
    args = p.parse_args()

    tests = ct.find_tests(args.folder)
    if not tests:
        raise SystemExit("No test subfolders with a trials file found.")
    sensors = ct.load_sensors(args.calibration) if args.calibration else None
    per_sensor, per_test = ct.summarize(tests, sensors)

    out_dir = args.out or os.path.join(args.folder, "figures", "elements")
    os.makedirs(out_dir, exist_ok=True)
    for path in (panel_totals(per_test, out_dir), panel_maps(per_sensor, per_test, out_dir),
                 panel_profiles(per_sensor, per_test, out_dir)):
        print("wrote", path)


if __name__ == "__main__":
    main()
