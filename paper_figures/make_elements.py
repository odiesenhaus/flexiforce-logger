"""
make_elements.py
-----------------
Makes the three panels of a publication figure for one set of gripper tests,
sized to a double-column journal figure (183 mm wide), as 600 DPI PNGs that
render.tsx then composes into one PDF:

    A  overall grip per finger set, split by side
    B  pressure (or force) map of every finger set
    C  pressure (or force) around each side, one small panel per finger set

    python paper_figures/make_elements.py "Test 2 - Recalibrated Sensors" --calibration calibration.json
    python paper_figures/make_elements.py "Test 1 - Uncalibrated Center"
    python paper_figures/make_elements.py "Test 1 - Uncalibrated Center" --unit N

Pressure (MPa) is each sensor's force spread evenly over its 3.8 mm sensing
circle. Positions are angles around the cylinder from the horizontal axis
through each side's middle sensor, 20° apart.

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
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

WIDTH_IN = 7.0  # leaves a little margin inside the 183 mm (7.2 in) figure
DPI = 600
DEGREES_PER_STEP = 20  # between neighboring sensors; ARC_POSITIONS_IN steps by 0.5 in
SENSORS_PER_TEST = sum(len(c) for c in ct.SIDES.values())
AREA = ct.SENSING_AREA_MM2

UNITS = {
    # A sums force over the ten sensors, so in MPa it's that force over their combined sensing area
    "MPa": {"sensor": 1 / AREA, "total": 1 / (SENSORS_PER_TEST * AREA),
            "sensor_label": "Net pressure (MPa)", "total_label": "Mean pressure,\nall sensors (MPa)",
            "cell_digits": 2, "total_digits": 3},
    "N": {"sensor": 1.0, "total": 1.0,
          "sensor_label": "Net force (N)", "total_label": "Total grip force (N)",
          "cell_digits": 1, "total_digits": 1},
}

# Okabe-Ito blue and vermillion: readable with every common type of color blindness
SIDE_COLORS = {"Side A": "#0072B2", "Side B": "#D55E00"}
INK, MUTED, AXIS = "#000000", "#4d4d4d", "#333333"
# viridis, which is perceptually even and colorblind-safe, for magnitude
VALUE_CMAP = plt.get_cmap("viridis")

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
    "xtick.color": AXIS,
    "ytick.color": AXIS,
    "legend.frameon": False,
    "legend.fontsize": 7,
    "lines.linewidth": 1.2,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
})


def degrees(arc_in):
    return arc_in / 0.5 * DEGREES_PER_STEP


def degree_label(value):
    value = round(value)
    return "0°" if value == 0 else f"{'+' if value > 0 else '−'}{abs(value)}°"


def save(fig, out_dir, name):
    path = os.path.join(out_dir, name)
    fig.savefig(path, dpi=DPI, transparent=True)
    plt.close(fig)
    return path


def panel_totals(per_test, unit, out_dir):
    u = UNITS[unit]
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 2.05))
    fig.subplots_adjust(left=0.085, right=0.995, top=0.93, bottom=0.13)
    x = list(range(len(per_test)))
    width = 0.55
    ax.bar(x, per_test.side_a, width, color=SIDE_COLORS["Side A"], label="Side A", zorder=2)
    ax.bar(x, per_test.side_b, width, bottom=per_test.side_a, color=SIDE_COLORS["Side B"],
           label="Side B", edgecolor="white", linewidth=0.8, zorder=2)
    ax.errorbar(x, per_test.total, yerr=per_test.total_sd, fmt="none", ecolor=INK, elinewidth=0.8,
                capsize=2.5, capthick=0.8, zorder=3)
    for i, row in per_test.iterrows():
        offsets = [0.34 + 0.055 * k for k in range(len(row.trials))]
        ax.scatter([i + o for o in offsets], row.trials, s=6, color=MUTED, linewidths=0, zorder=3,
                   label="Individual trial" if i == 0 else None)
    top = max((per_test.total + per_test.total_sd).max(), max(max(t) for t in per_test.trials))
    ax.set_ylim(0, top * 1.2)
    for i, row in per_test.iterrows():
        label = f"{'≥' if row.any_saturated else ''}{row.total:.{u['total_digits']}f}"
        ax.text(i, row.total + row.total_sd + top * 0.025, label, ha="center", va="bottom", fontsize=7, color=INK)
    ax.set_xticks(x, per_test.test)
    ax.set_xlim(-0.6, len(x) - 0.25)
    ax.set_ylabel(u["total_label"])
    ax.tick_params(axis="x", length=0)
    ax.legend(ncol=3, loc="upper left", handlelength=1.2, columnspacing=1.2, borderaxespad=0.1)
    return save(fig, out_dir, "panel_a.png")


def nice_top(value):
    """Rounds a color scale's top up to the next whole step (0.37 -> 0.4), so the colors use most of the scale."""
    power = 10 ** math.floor(math.log10(value))
    return math.ceil(value / power - 1e-9) * power


def panel_maps(per_sensor, per_test, unit, out_dir):
    u = UNITS[unit]
    tests = list(per_test.test)
    vmax = nice_top(per_sensor.value.max())
    fig = plt.figure(figsize=(WIDTH_IN, 2.15))
    left, right, gap = 0.065, 0.875, 0.012
    cell_w = (right - left - gap * (len(tests) - 1)) / len(tests)
    for k, name in enumerate(tests):
        ax = fig.add_axes([left + k * (cell_w + gap), 0.1, cell_w, 0.78])
        data = per_sensor[per_sensor.test == name].set_index("channel")
        for col, channels in enumerate(ct.SIDES.values()):
            for row, ch in enumerate(channels):
                r = data.loc[ch]
                value = max(0.0, r.value)
                color = VALUE_CMAP(value / vmax)
                ax.add_patch(Rectangle((col, 4 - row), 1, 1, facecolor=color, edgecolor="white", linewidth=0.8))
                luminance = 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]
                ax.text(col + 0.5, 4 - row + 0.5, f"{'≥' if r.saturated_trials else ''}{value:.{u['cell_digits']}f}",
                        ha="center", va="center", fontsize=6, color=INK if luminance > 0.5 else "white")
        ax.set_xlim(0, 2)
        ax.set_ylim(0, 5)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_xticks([0.5, 1.5], ["A", "B"])
        ax.tick_params(length=0, pad=2)
        if k == 0:
            ax.set_yticks([4.5, 3.5, 2.5, 1.5, 0.5], [degree_label(degrees(a)) for a in ct.ARC_POSITIONS_IN])
            ax.set_ylabel("Angular position", labelpad=2)
        else:
            ax.set_yticks([])
        ax.set_title(name, pad=3)
    cax = fig.add_axes([0.9, 0.1, 0.012, 0.78])
    bar = fig.colorbar(plt.cm.ScalarMappable(cmap=VALUE_CMAP, norm=plt.Normalize(0, vmax)), cax=cax)
    bar.set_label(u["sensor_label"], labelpad=3)
    bar.outline.set_linewidth(0.5)
    bar.ax.tick_params(labelsize=7, width=0.6, length=2)
    return save(fig, out_dir, "panel_b.png")


def panel_profiles(per_sensor, per_test, unit, out_dir):
    u = UNITS[unit]
    tests = list(per_test.test)
    cols = 4
    rows = math.ceil(len(tests) / cols)
    fig, axes = plt.subplots(rows, cols, figsize=(WIDTH_IN, 1.55 * rows + 0.35), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.085, right=0.995, top=0.94, bottom=0.14, wspace=0.12, hspace=0.42)
    axes = axes.flatten()
    top = (per_sensor.value + per_sensor.value_sd).max() * 1.08
    ticks = sorted({degrees(a) for a in ct.ARC_POSITIONS_IN}, reverse=True)
    for ax, name in zip(axes, tests):
        data = per_sensor[per_sensor.test == name]
        for side, color in SIDE_COLORS.items():
            s = data[data.side == side].sort_values("arc_in")
            ax.errorbar(s.arc_in.map(degrees), s.value, yerr=s.value_sd, color=color, marker="o", markersize=2.8,
                        linewidth=1.1, elinewidth=0.6, capsize=1.5, capthick=0.6)
            sat = s[s.saturated_trials > 0]
            ax.scatter(sat.arc_in.map(degrees), sat.value, s=34, facecolors="none", edgecolors=INK,
                       linewidths=0.7, zorder=4)
        ax.axhline(0, color="#999999", linewidth=0.5, zorder=0)
        ax.set_title(name, loc="left", pad=2)
        ax.set_ylim(-0.07 * top, top)
        span = ticks[0] + DEGREES_PER_STEP * 0.35
        ax.set_xlim(span, -span)  # top of the gripper on the left
        ax.set_xticks(ticks, [degree_label(t) for t in ticks])
        ax.tick_params(axis="x", labelsize=6.5)
    for ax in axes[len(tests):]:
        ax.axis("off")
    if len(tests) < len(axes):
        handles = [Line2D([], [], color=c, marker="o", markersize=2.8, linewidth=1.1, label=s)
                   for s, c in SIDE_COLORS.items()]
        handles.append(Line2D([], [], marker="o", linestyle="none", markerfacecolor="none", markeredgecolor=INK,
                              markersize=5.5, markeredgewidth=0.7, label="Saturated (lower bound)"))
        axes[len(tests)].legend(handles=handles, loc="center", handlelength=1.6)
    fig.supylabel(u["sensor_label"], x=0.012, fontsize=8)
    fig.supxlabel("Angular position from the horizontal axis (+ is up)", y=0.015, fontsize=8)
    # a panel with an empty slot below it needs its own tick labels
    for ax in axes[len(tests) - cols:len(tests)]:
        ax.xaxis.set_tick_params(labelbottom=True)
    return save(fig, out_dir, "panel_c.png")


def in_unit(per_sensor, per_test, unit):
    """Copies of the tables in the chosen unit, with plain column names for plotting."""
    u = UNITS[unit]
    sensors = per_sensor.copy()
    sensors["value"] = sensors.net_mean_N * u["sensor"]
    sensors["value_sd"] = sensors.net_sd_N * u["sensor"]
    tests = per_test.copy()
    tests["side_a"] = tests.side_a_mean_N * u["total"]
    tests["side_b"] = tests.side_b_mean_N * u["total"]
    tests["total"] = tests.total_mean_N * u["total"]
    tests["total_sd"] = tests.total_sd_N * u["total"]
    tests["trials"] = tests.trial_totals_N.map(lambda values: [v * u["total"] for v in values])
    return sensors, tests


def main():
    p = argparse.ArgumentParser(description="Make the panels of a publication figure for one set of gripper tests.")
    p.add_argument("folder", help="Folder with one subfolder per test, as for compare_tests.py")
    p.add_argument("--calibration", default=None, help="Recalculate newtons with this calibration.json")
    p.add_argument("--unit", choices=sorted(UNITS), default="MPa", help="Show pressure (MPa, default) or force (N)")
    p.add_argument("--out", default=None, help="Where to write the panels (default: <folder>/figures/elements)")
    args = p.parse_args()

    tests = ct.find_tests(args.folder)
    if not tests:
        raise SystemExit("No test subfolders with a trials file found.")
    sensors = ct.load_sensors(args.calibration) if args.calibration else None
    per_sensor, per_test = in_unit(*ct.summarize(tests, sensors), args.unit)

    out_dir = args.out or os.path.join(args.folder, "figures", "elements")
    os.makedirs(out_dir, exist_ok=True)
    for path in (panel_totals(per_test, args.unit, out_dir), panel_maps(per_sensor, per_test, args.unit, out_dir),
                 panel_profiles(per_sensor, per_test, args.unit, out_dir)):
        print("wrote", path)


if __name__ == "__main__":
    main()
