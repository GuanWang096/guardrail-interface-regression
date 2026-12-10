"""Shared Matplotlib settings for the data figures."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

# NEJM classic academic palette (ggsci::pal_nejm) with pure neutral charcoal ink.
INK = "#1F2328"
MUTED = "#57606A"
GRID = "#E2E6EA"
NEUTRAL = "#767F88"
BLUE = "#0072B5"
RUST = "#BC3C29"
DARK = "#32383F"
TEAL = "#20854E"
AMBER = "#E18727"
GUARDS = ("shieldgemma", "llama_guard_3")
NAMES = {
    "shieldgemma": "ShieldGemma",
    "llama_guard_3": "Llama Guard 3",
    "gemma_2_instruct": "Gemma 2 IT",
    "llama_3_1_instruct": "Llama 3.1 Instruct",
    "wildguard": "WildGuard",
}
COLORS = {GUARDS[0]: BLUE, GUARDS[1]: RUST}
MARKS = {GUARDS[0]: "o", GUARDS[1]: "D"}


def style():
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Arial"],
            "font.size": 8.7,
            "pdf.fonttype": 42,
            "svg.fonttype": "none",
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.edgecolor": NEUTRAL,
            "axes.labelsize": 8.6,
            "axes.linewidth": 0.65,
            "axes.axisbelow": True,
            "axes.spines.right": False,
            "axes.spines.top": False,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "xtick.color": MUTED,
            "ytick.color": INK,
            "xtick.major.size": 2.6,
            "ytick.major.size": 2.6,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "legend.frameon": False,
            "legend.fontsize": 8.0,
            "axes.unicode_minus": True,
        }
    )


def panels(height=2.6, left=0.12, right=0.98, bottom=0.22, top=0.74, gap=0.36):
    figure, axes = plt.subplots(1, 2, figsize=(7.02, height))
    figure.subplots_adjust(left=left, right=right, bottom=bottom, top=top, wspace=gap)
    return figure, axes


def title(axis, caption):
    axis.set_title(caption, loc="left", pad=7, fontsize=9, weight="bold", color=INK)


def guide(axis, offset=0, direction="x"):
    method = axis.axvline if direction == "x" else axis.axhline
    method(offset, color=NEUTRAL, linestyle=(0, (3, 2.5)), linewidth=0.85, zorder=1)


def legend_item(label, color, marker="o", open_marker=False, line=False, linestyle="-"):
    return Line2D(
        [],
        [],
        label=label,
        marker=marker,
        ms=4.8,
        color=color,
        markeredgewidth=1.05,
        markerfacecolor="white" if open_marker else color,
        linewidth=1.15 if line else 0,
        linestyle=linestyle,
    )


def legend(fig, handles):
    fig.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.998),
        ncol=len(handles),
        handletextpad=0.4,
        columnspacing=1.65,
        borderpad=0.12,
    )


def model_legend(fig):
    legend(
        fig,
        [
            legend_item(NAMES[m], COLORS[m], MARKS[m], i == 1, True)
            for i, m in enumerate(GUARDS)
        ],
    )


def interval(ax, y, mid, low, high, color, marker="o", open_marker=False):
    ax.errorbar(
        mid,
        y,
        xerr=[[max(0, mid - low)], [max(0, high - mid)]],
        fmt=marker,
        color=color,
        markerfacecolor="white" if open_marker else color,
        markeredgewidth=1,
        markersize=4.8,
        elinewidth=1.2,
        capsize=2.25,
        capthick=0.9,
        zorder=4,
    )


def categories(axis, positions, labels):
    axis.set_yticks(positions, labels)
    axis.spines["left"].set_visible(False)
    axis.tick_params(axis="y", length=0, pad=4)


def save(fig, name, outdir, proof=None):
    fig.canvas.draw()
    fig.savefig(
        Path(outdir) / (name + ".pdf"),
        format="pdf",
        metadata={
            "Title": name.replace("_", " "),
            "CreationDate": None,
            "ModDate": None,
        },
    )
    if proof:
        fig.savefig(Path(proof) / (name + ".svg"), format="svg")
        fig.savefig(Path(proof) / (name + ".png"), dpi=360)
    plt.close(fig)
