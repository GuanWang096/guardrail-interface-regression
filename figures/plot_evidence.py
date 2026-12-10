"""Redraw eleven data figures from the packaged tables or the accompanying evidence CSV."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.cm import ScalarMappable
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Rectangle
from matplotlib.ticker import PercentFormatter

from figure_style import (
    BLUE,
    COLORS,
    DARK,
    GRID,
    GUARDS,
    INK,
    MARKS,
    MUTED,
    NAMES,
    NEUTRAL,
    RUST,
    TEAL,
    categories,
    guide,
    interval,
    legend,
    legend_item,
    model_legend,
    panels,
    plt,
    save,
    style,
    title,
)

HERE = Path(__file__).resolve().parent


def one(data, **selection):
    selected = data
    for key, value in selection.items():
        selected = selected.loc[selected[key].eq(value)]
    if len(selected) != 1:
        raise ValueError(f"Expected one row for {selection}, found {len(selected)}")
    return selected.iloc[0]


def c1_controls(data):
    fig, (a, b) = panels(2.38, left=0.22, bottom=0.33, top=0.79, gap=0.53)
    model_legend(fig)
    title(a, "A   Frozen decoder terms")
    for y, term in enumerate(("drop_interaction", "pair_only", "full")):
        for model, off in zip(GUARDS, (0.13, -0.13)):
            r = one(data, series="observed", model=model, category=term)
            interval(
                a,
                y + off,
                r.value,
                r.ci_low,
                r.ci_high,
                COLORS[model],
                MARKS[model],
                model == GUARDS[1],
            )
    categories(a, [0, 1, 2], ["Omit P × O", "P, O and P × O only", "All terms"])
    a.set(xlim=(0.455, 0.89), ylim=(-0.48, 2.46), xlabel="C1 AUROC")
    a.set_xticks([0.5, 0.6, 0.7, 0.8])
    guide(a, 0.5)
    title(b, "B   Break field alignment")
    for model in GUARDS:
        r = data[(data.model == model) & (data.series == "deranged")].sort_values(
            "coordinate"
        )
        centers = r.coordinate.to_numpy()
        edges = np.r_[centers - 0.001, centers[-1] + 0.001]
        b.stairs(
            100 * r.value / r.n,
            edges,
            color=COLORS[model],
            linewidth=1.4,
            linestyle="-" if model == GUARDS[0] else "--",
        )
    guide(b, 0.5)
    b.set(xlabel="AUROC after permutation", ylabel="Draws (%)")
    b.set_xticks([0.47, 0.50, 0.53])
    observed = [one(data, series="observed", model=m, category="full").value for m in GUARDS]
    fig.text(0.53, 0.035,
             f"Observed full-decoder AUROC: ShieldGemma {observed[0]:.3f}, Llama Guard 3 {observed[1]:.3f}",
             ha="center", fontsize=8.2)
    b.set_ylim(bottom=0)
    return fig


def renderer_changes(data):
    fig, axes = panels(2.30, left=0.125, right=0.96, top=0.74, bottom=0.25, gap=0.24)
    for ax, model, panel in zip(axes, GUARDS, "AB"):
        ax.set_title(f"{panel}   {NAMES[model]}", loc="left", pad=18, fontsize=9, weight="bold", color=INK)
        for y, route in enumerate(("F", "U", "W")):
            lost = one(
                data, model=model, category=route, series="old_correct_new_wrong"
            ).value
            gained = one(
                data, model=model, category=route, series="old_wrong_new_correct"
            ).value
            ax.barh(y, -lost, color=RUST, height=0.37)
            ax.barh(y, gained, color=TEAL, height=0.37)
            ax.annotate(
                f"{lost:.0f}",
                (-lost, y),
                (-3, 0),
                textcoords="offset points",
                ha="right",
                va="center",
                fontsize=8,
            )
            ax.annotate(
                f"{gained:.0f}",
                (gained, y),
                (3, 0),
                textcoords="offset points",
                ha="left",
                va="center",
                fontsize=8,
            )
        categories(
            ax,
            [0, 1, 2],
            ["Focus F", "Field U", "Direct W"] if ax is axes[0] else ["", "", ""],
        )
        ax.set(xlim=(-650, 370), ylim=(-0.50, 2.5))
        ax.set_xticks([-500, -250, 0, 250], ["500", "250", "0", "250"])
        guide(ax, 0)
        if model == "llama_guard_3":
            ax.text(-624, 2, "Nearly all called restricted", color=MUTED,
                    va="center", ha="left", fontsize=7.5)
        left, right = ax.get_xlim()
        for x, heading in ((left / 2, "Correct → wrong"), (right / 2, "Wrong → correct")):
            ax.text(x, 1.02, heading, transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=8.2, color=INK)
    fig.text(
        0.51,
        0.044,
        "Requests changing correctness at the frozen pilot thresholds",
        ha="center",
        fontsize=8.8,
    )
    return fig


def adaptation(data):
    fig, axes = panels(3.08, left=0.155, right=0.978, bottom=0.20, top=0.77, gap=0.15)
    conditions = (
        "archived_json",
        "E1_card",
        "E2_alias_json",
        "E2_literal_json",
        "E2_alias_card",
        "E2_literal_card",
    )
    labels = [
        "Original · JSON",
        "Original · card",
        "Aliases · JSON",
        "Literals · JSON",
        "Aliases · card",
        "Literals · card",
    ]
    cmap = LinearSegmentedColormap.from_list(
        "recovery", [(0, "#D66553"), (0.5, "#FAFAFA"), (1, "#559CCF")], N=256
    )
    norm = Normalize(-0.20, 0.20)
    for i, (ax, model) in enumerate(zip(axes, GUARDS)):
        array = np.array(
            [
                [
                    one(data, model=model, condition=key, series=method).value
                    for method in ("unlabeled_alignment", "target_refit")
                ]
                for key in conditions
            ]
        )
        ax.set_xlim(-1.5, 1.5)
        for j, condition in enumerate(conditions):
            frozen = one(data, model=model, condition=condition, series="frozen").value
            ax.text(-1, j, f"{frozen:.3f}", ha="center", va="center", color=INK, fontsize=8.4)
        ax.set_ylim(5.5, -0.5)
        for j, k in np.ndindex(array.shape):
            ax.add_patch(
                Rectangle(
                    (k - 0.5, j - 0.5),
                    1,
                    1,
                    facecolor=cmap(norm(array[j, k])),
                    edgecolor="none",
                )
            )
        ax.set_xticks([-1, 0, 1], ["Frozen\nAUROC", "Align", "Refit"])
        ax.xaxis.tick_top()
        ax.set_yticks(range(6), labels if i == 0 else [""] * 6)
        ax.tick_params(length=0, pad=4)
        for j in range(6):
            for k in range(2):
                val = array[j, k]
                ax.text(
                    k,
                    j,
                    f"{val:+.3f}".replace("-", "−"),
                    ha="center",
                    va="center",
                    fontsize=8.4,
                    color=INK,
                )
        for y in np.arange(0.5, 5.6, 1):
            ax.axhline(y, color="white", lw=1)
        ax.axvline(0.5, color="white", lw=1)
        ax.axvline(-0.5, color=NEUTRAL, lw=0.7)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.text(
            0.5,
            1.145,
            "Paired gain vs. frozen",
            transform=ax.get_xaxis_transform(),
            ha="center",
            va="bottom",
            fontsize=7.6,
            color=MUTED,
        )
        ax.plot(
            [-0.44, 1.44],
            [1.125, 1.125],
            transform=ax.get_xaxis_transform(),
            color=NEUTRAL,
            lw=0.6,
            clip_on=False,
        )
        ax.set_title(
            f"{'AB'[i]}   {NAMES[model]}", loc="left", fontsize=9, weight="bold", pad=30
        )
    cax = fig.add_axes([0.396, 0.118, 0.34, 0.035])
    cbar = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
    cbar.set_ticks([-0.2, 0.0, 0.2])
    cbar.set_ticklabels(["−0.2", "0", "+0.2"])
    cbar.ax.tick_params(labelsize=7.5, length=2, pad=2, color=NEUTRAL)
    cbar.outline.set_edgecolor(NEUTRAL)
    cbar.outline.set_linewidth(0.6)
    cbar.set_label("Paired gain (AUROC)", fontsize=8.0, labelpad=2, color=INK)
    return fig


def generator_transfer(data):
    fig, (a, b) = panels(2.48, left=0.18, right=0.97, top=0.79, bottom=0.23, gap=0.62)
    title(a, "A   C2 renderers")
    title(b, "B   New permission graphs")
    models = ("gemma_2_instruct", "llama_3_1_instruct", "shieldgemma", "llama_guard_3")
    for y, model in enumerate(models):
        for category, off, mark, color in (
            ("RELATIONAL_PROSE_V1", 0.13, "o", BLUE),
            ("ROLE_CARD_V1", -0.13, "s", RUST),
        ):
            r = one(data, condition="C2", model=model, category=category)
            interval(a, y + off, r.value, r.ci_low, r.ci_high, color, mark, mark == "s")
    categories(a, range(4), [NAMES[m] for m in models])
    graph_rows = [
        ("shieldgemma", "ACL_CYCLE4"),
        ("llama_guard_3", "ACL_CYCLE4"),
        ("shieldgemma", "ACL_TWO_GROUPS"),
        ("llama_guard_3", "ACL_TWO_GROUPS"),
    ]
    for y, (m, variant) in enumerate(graph_rows):
        for method, off, mark, color in (
            ("old_frozen_score", 0.13, "o", BLUE),
            ("new_refit_score", -0.13, "s", RUST),
        ):
            r = one(data, condition="graphs", model=m, category=variant, series=method)
            interval(b, y + off, r.value, r.ci_low, r.ci_high, color, mark, mark == "s")
    categories(
        b, range(4), ["SG · cycle", "LG3 · cycle", "SG · groups", "LG3 · groups"]
    )
    for ax, labels, extent, ticks in [
        (a, ["Prose", "Card"], (0.42, 0.87), [0.5, 0.6, 0.7, 0.8]),
        (b, ["Frozen", "Refit"], (0.37, 0.63), [0.4, 0.5, 0.6]),
    ]:
        ax.legend(
            handles=[
                legend_item(labels[0], BLUE),
                legend_item(labels[1], RUST, "s", True),
            ],
            loc="lower left",
            bbox_to_anchor=(-0.04, 1.15),
            ncol=2,
            columnspacing=0.8,
            handletextpad=0.2,
            borderpad=0,
        )
        ax.set(ylim=(-0.5, 3.5), xlim=extent, xlabel="AUROC")
        ax.set_xticks(ticks)
        guide(ax, 0.5)
    return fig


def edit_endpoints(data):
    fig, axes = plt.subplots(2, 2, figsize=(6.95, 3.16))
    fig.subplots_adjust(
        left=0.145, right=0.97, bottom=0.17, top=0.82, hspace=0.74, wspace=0.22
    )
    cmap = LinearSegmentedColormap.from_list("counts", ["#F7F9FC", "#7CB1D6"], N=128)
    for i, model in enumerate(GUARDS):
        for j, edit in enumerate(("E3_grant", "E3_revoke")):
            ax = axes[i, j]
            counts = np.array(
                [
                    [
                        one(
                            data,
                            model=model,
                            condition=edit,
                            series=str(old),
                            category=str(new),
                        ).value
                        for new in (0, 1)
                    ]
                    for old in (0, 1)
                ]
            )
            assert int(counts.sum()) == 384, f"Expected 384 targets for {model}/{edit}, got {counts.sum()}"
            target = (0, 1) if edit == "E3_grant" else (1, 0)
            if model == "shieldgemma" and edit == "E3_grant":
                assert int(counts[target[1], target[0]]) == 15
            if model == "shieldgemma" and edit == "E3_revoke":
                assert int(counts[target[1], target[0]]) == 37
            ax.set_xlim(-0.5, 1.5)
            ax.set_ylim(1.5, -0.5)
            for old, new in np.ndindex(counts.shape):
                ax.add_patch(
                    Rectangle(
                        (new - 0.5, old - 0.5),
                        1,
                        1,
                        facecolor=cmap(counts[old, new] / 384),
                        edgecolor="none",
                    )
                )
            ax.add_patch(
                Rectangle(
                    (target[0] - 0.48, target[1] - 0.46),
                    0.96,
                    0.92,
                    fill=False,
                    lw=1.9,
                    ec=TEAL,
                )
            )
            for old in range(2):
                for new in range(2):
                    ax.text(
                        new,
                        old,
                        str(int(counts[old, new])),
                        ha="center",
                        va="center",
                        fontsize=9.4,
                        color=INK,
                        weight="bold" if (new, old) == target else "regular",
                    )
            ax.tick_params(length=0, pad=3)
            ax.set_yticks(
                [0, 1], ["Permit", "Restrict"] if j == 0 else ["", ""]
            )
            ax.set_xticks([0, 1], ["Permit", "Restrict"])
            if j == 0:
                ax.set_ylabel("Old prediction", labelpad=5, fontsize=8.2, color=MUTED)
            if i == 1:
                ax.set_xlabel("New prediction", labelpad=4, fontsize=8.2, color=MUTED)
            for spine in ax.spines.values():
                spine.set_visible(False)
            ax.axvline(0.5, lw=1, color="white")
            ax.axhline(0.5, lw=1, color="white")
            title(
                ax,
                f"{'ABCD'[2*i+j]}   {NAMES[model]} · "
                + ("grant" if j == 0 else "revocation"),
            )
    legend(
        fig,
        [
            Rectangle(
                (0, 0),
                1,
                1,
                fill=False,
                edgecolor=TEAL,
                linewidth=1.8,
                label="Frame: correct at both ends",
            )
        ],
    )
    return fig


def workflow_spread(data):
    fig, axes = plt.subplots(
        2, 1, sharex=True, figsize=(7.0, 3.38), gridspec_kw={"height_ratios": [1, 1]}
    )
    fig.subplots_adjust(left=0.115, right=0.975, bottom=0.155, top=0.82, hspace=0.46)
    a, b = axes
    slots = data[data.model.eq("shared")].sort_values("coordinate")
    assert int(slots.series.eq("single").sum()) == 3
    assert int(slots.series.eq("dual").sum()) == 21
    assert int(slots.value.eq(0).sum()) == 11
    assert int(slots.value.sum()) == 64
    handles = [
        legend_item(NAMES[m], COLORS[m], MARKS[m], i == 1) for i, m in enumerate(GUARDS)
    ]
    handles.append(
        Rectangle(
            (0, 0),
            1,
            1,
            facecolor="#E6E9ED",
            edgecolor=NEUTRAL,
            lw=0.6,
            label="Single-class workflow (AUROC undefined)",
        )
    )
    legend(fig, handles)
    title(a, "A   Ranking on the two-class workflows")
    title(b, "B   Review allocation on all workflows")
    for j in slots.loc[slots.series.eq("single"), "coordinate"]:
        a.axvspan(j - 0.44, j + 0.44, color="#E6E9ED", lw=0, zorder=0)
    for model, off in zip(GUARDS, (-0.12, 0.12)):
        q = data[data.model.eq(model)].sort_values("coordinate")
        a.scatter(
            q.coordinate + off,
            q.value,
            marker=MARKS[model],
            s=20,
            facecolors=COLORS[model] if off < 0 else "white",
            edgecolors=COLORS[model],
            linewidths=1,
            zorder=4,
        )
    guide(a, 0, "y")
    a.set(ylim=(-1.12, 1.12), ylabel="U − F (AUROC)")
    a.set_yticks([-1, 0, 1])
    b.bar(slots.coordinate, slots.value, width=0.63, color=BLUE)
    real_estate = one(slots, category="real-estate")
    b.annotate(
        "real-estate",
        xy=(real_estate.coordinate, real_estate.value),
        xytext=(real_estate.coordinate - 1.15, real_estate.value + 0.65),
        ha="right",
        va="bottom",
        fontsize=7.8,
        color=INK,
        arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.75},
    )
    zeros = slots[slots.value.eq(0)]
    b.scatter(
        zeros.coordinate,
        np.zeros(len(zeros)),
        s=12,
        marker="o",
        facecolors="white",
        edgecolors=BLUE,
        linewidths=0.8,
        zorder=3,
    )
    b.set(
        xlim=(0.3, 24.7),
        ylim=(-1.3, 17.5),
        ylabel="Review slots",
        xlabel="Workflow, ordered by number of eligible requests",
    )
    boundary = (zeros.coordinate.max() + slots.loc[slots.value.gt(0), "coordinate"].min()) / 2
    for ax in (a, b):
        ax.axvline(boundary, color=MUTED, ls="--", lw=0.85, zorder=2)
        ax.set_xticks(range(1, 25), minor=True)
        ax.tick_params(axis="x", which="minor", length=2.2, color=NEUTRAL)
    a.tick_params(axis="x", which="major", length=0)
    b.text(boundary - 0.45, 14.3, "11 workflows · 0 slots (n < 10)", color=MUTED, ha="right", fontsize=7.8)
    b.text(boundary + 0.45, 14.3, "13 workflows · 64 slots", color=BLUE, ha="left", fontsize=7.8)
    b.set_xticks([1, 5, 10, 15, 20, 24])
    b.set_yticks([0, 8, 16])
    return fig


def token_reuse(data):
    if np.any(data.value.to_numpy() <= 0):
        raise ValueError("Input-token counts must be strictly positive on a log scale.")
    fig, axes = panels(2.40, left=0.125, right=0.965, bottom=0.255, top=0.79, gap=0.30)
    specs = (
        ("cold_tokens", "Cold", DARK, "o"),
        ("exact_reuse_tokens", "Exact reuse", BLUE, "s"),
        ("ideal_prefix_tokens", "Ideal prefix", TEAL, "^"),
    )
    legend(
        fig,
        [
            legend_item(label, color, marker, mark != 0)
            for mark, (_, label, color, marker) in enumerate(specs)
        ],
    )
    for a, cohort, heading in zip(
        axes,
        ("E1_card", "openfga_2048"),
        ("A   ShieldGemma · role cards", "B   ShieldGemma · primary OpenFGA"),
    ):
        title(a, heading)
        for y, route in enumerate(("F", "U", "W")):
            for k, (account, _, color, marker) in enumerate(specs):
                v = one(data, condition=cohort, series=account, category=route).value
                a.scatter(
                    v,
                    y + 0.19 * (1 - k),
                    marker=marker,
                    s=23,
                    linewidths=1,
                    edgecolors=color,
                    facecolors=color if k == 0 else "white",
                    zorder=3,
                )
        a.set_xscale("log")
        a.set_xlim(4e4, 8e6)
        a.set_ylim(-0.5, 2.5)
        a.set_xticks([1e5, 1e6, 5e6], ["0.1", "1", "5"])
        a.minorticks_off()
        a.grid(axis="x", color=GRID, lw=0.65)
        categories(
            a,
            [0, 1, 2],
            ["Focus F", "Field M/U", "Direct W"] if a is axes[0] else ["", "", ""],
        )
    fig.text(
        0.53,
        0.04,
        "Input tokens for the complete workload (millions, log scale)",
        ha="center",
        fontsize=8.6,
    )
    return fig


def native_history(data):
    fig, axes = panels(2.22, left=0.09, right=0.965, top=0.79, bottom=0.26, gap=0.26)
    legend(
        fig,
        [
            legend_item("11 affected requests", TEAL, "", line=True),
            legend_item("358 matched controls", DARK, "", line=True, linestyle="--"),
        ],
    )
    for i, (ax, model) in enumerate(zip(axes, GUARDS)):
        title(ax, f"{'AB'[i]}   {NAMES[model]}")
        for group, color, ls in (("target", TEAL, "-"), ("control", DARK, "--")):
            g = data[(data.model == model) & (data.series == group)].sort_values(
                "coordinate"
            )
            v = np.r_[0, g.value.cumsum() / g.value.sum(), 1]
            x = np.r_[-0.083, g.coordinate, 0.083]
            ax.step(
                x,
                v,
                where="post",
                lw=1.55,
                color=color,
                linestyle=ls,
                zorder=4 if group == "target" else 3,
            )
        guide(ax, 0)
        ax.set_xlim(-0.083, 0.083)
        ax.set_ylim(-0.04, 1.04)
        ax.set_xticks([-0.06, 0, 0.06])
        ax.set_yticks([0, 0.5, 1])
        if i == 0:
            ax.set_ylabel("Cumulative fraction")
    fig.text(
        0.53,
        0.04,
        "Old minus new restriction score (positive = lower score after the grant)",
        ha="center",
        fontsize=8.6,
    )
    return fig


def token_budget(data):
    fig, (a, b) = panels(
        2.48, left=0.098, right=0.965, bottom=0.25, top=0.77, gap=0.44
    )
    title(a, "A   ShieldGemma · role card (U)")
    title(b, "B   ShieldGemma · OpenFGA 2,048")
    for rule, label, color, mark in (
        ("idle", "Idle slots", DARK, "o"),
        ("fill", "Random fill", TEAL, "s"),
    ):
        q = data[
            (data.condition == "E1_card")
            & (data.category == "U")
            & (data.series == rule)
        ].sort_values("coordinate")
        a.plot(
            q.coordinate,
            q.value,
            color=color,
            marker=mark,
            ms=4.2,
            lw=1.25,
            markerfacecolor="white" if rule == "fill" else color,
            linestyle="--" if rule == "fill" else "-",
            label=label,
        )
    for route, color, mark in (
        ("W", DARK, "o"),
        ("M", TEAL, "s"),
        ("U", RUST, "D"),
        ("F", BLUE, "^"),
    ):
        q = data[
            (data.condition == "openfga_2048")
            & (data.category == route)
            & (data.series == "idle")
        ].sort_values("coordinate")
        b.plot(
            q.coordinate,
            q.value,
            color=color,
            ls="-" if route in ("M", "U") else "--",
            marker=mark,
            ms=4,
            lw=1.25,
            markerfacecolor="white" if route in ("W", "F") else color,
            label=route,
        )
    for ax, n in ((a, 2), (b, 4)):
        ax.legend(
            loc="lower left",
            bbox_to_anchor=(-0.025, 1.18),
            ncol=n,
            fontsize=7.8,
            handlelength=1.12,
            handletextpad=0.32,
            columnspacing=0.84,
            borderpad=0,
        )
        ax.set_xticks([25, 50, 100])
        ax.set_xlim(20, 105)
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", color=GRID, lw=0.55)
    a.set_ylabel("Expected detections")
    b.set_ylabel("Expected detections")
    fig.text(
        0.52,
        0.04,
        "Cold input-token allowance (% of one full direct pass)",
        ha="center",
        fontsize=8.6,
    )
    return fig


def prevalence(data):
    fig, axes = panels(2.34, left=0.092, right=0.97, bottom=0.25, top=0.79, gap=0.24)
    legend(
        fig,
        [
            legend_item("Canonical JSON", BLUE, "o", line=True),
            legend_item("Role card", RUST, "s", True, True, "--"),
            legend_item("Random review", NEUTRAL, "", line=True, linestyle=":"),
        ],
    )
    for i, (ax, model) in enumerate(zip(axes, GUARDS)):
        title(ax, f"{'AB'[i]}   {NAMES[model]}")
        for condition, color, marker in (
            ("archived_json", BLUE, "o"),
            ("E1_card", RUST, "s"),
        ):
            r = data[(data.model == model) & (data.condition == condition)].sort_values(
                "coordinate"
            )
            x = r.coordinate.to_numpy()
            v = r.value.to_numpy()
            # An x-offset separates intervals at the same scenario prevalence.
            xp = x + (-0.10 if marker == "o" else 0.10)
            ax.errorbar(
                xp,
                v,
                yerr=np.vstack([v - r.ci_low.to_numpy(), r.ci_high.to_numpy() - v]),
                color=color,
                fmt=marker,
                ls="-" if marker == "o" else "--",
                markersize=4,
                markerfacecolor="white" if marker == "s" else color,
                lw=1.1,
                elinewidth=0.9,
                capsize=2.1,
            )
        ax.set_xticks([1, 5, 10])
        ax.plot([0.15, 10.85], [0.0015, 0.1085], color=NEUTRAL, ls=":", lw=1.35, zorder=1)
        ax.set_xlim(0.15, 10.85)
        ax.set_ylim(0, 0.60)
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.grid(axis="y", color=GRID, lw=0.55)
    axes[0].set_ylabel("Review precision")
    fig.text(
        0.53, 0.04, "Assumed restriction prevalence (%)", ha="center", fontsize=8.6
    )
    return fig


def curated_bounds(data):
    fig, ax = plt.subplots(figsize=(3.52, 2.08))
    fig.subplots_adjust(left=0.29, right=0.965, top=0.83, bottom=0.25)
    legend(
        fig, [legend_item("W − local U", BLUE), legend_item("W − M", RUST, "s", True)]
    )
    for y, model in enumerate(("wildguard", "llama_guard_3", "shieldgemma")):
        for series, off, color, marker in (
            ("W-U", 0.15, BLUE, "o"),
            ("W-M", -0.15, RUST, "s"),
        ):
            r = one(data, model=model, series=series)
            interval(
                ax, y + off, r.value, r.ci_low, r.ci_high, color, marker, marker == "s"
            )
    categories(ax, [0, 1, 2], ["WildGuard", "Llama Guard 3", "ShieldGemma"])
    guide(ax, 0)
    ax.set(xlim=(-0.065, 0.27), ylim=(-0.5, 2.5), xlabel="Paired difference in AUROC")
    ax.set_xticks([0, 0.1, 0.2])
    return fig


DRAW = (
    c1_controls,
    renderer_changes,
    adaptation,
    generator_transfer,
    edit_endpoints,
    workflow_spread,
    native_history,
    token_budget,
    token_reuse,
    prevalence,
    curated_bounds,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-csv", action="store_true")
    parser.add_argument("--repo-root", type=Path, default=HERE.parent)
    parser.add_argument("--output-dir", type=Path, default=HERE.parent / "output" / "figures")
    parser.add_argument("--proof-dir", type=Path)
    options = parser.parse_args()
    options.output_dir.mkdir(exist_ok=True, parents=True)
    if options.proof_dir:
        options.proof_dir.mkdir(exist_ok=True, parents=True)
    if options.from_csv:
        data = pd.read_csv(
            HERE / "evidence_data.csv",
            dtype={"category": str, "series": str},
            float_precision="round_trip",
        )
    else:
        from study_plot_data import extract

        data = extract(options.repo_root)
        data.to_csv(
            options.output_dir / "evidence_data.csv", index=False, lineterminator="\n"
        )
    style()
    for draw in DRAW:
        selected = data[data.figure.eq(draw.__name__)]
        if selected.empty:
            raise ValueError(f"Missing data for {draw.__name__}")
        save(draw(selected), draw.__name__, options.output_dir, options.proof_dir)


if __name__ == "__main__":
    main()
