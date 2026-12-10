"""Redraw the policy-edit figure from frozen effect estimates or the accompanying plotting table."""

import argparse
import csv
from pathlib import Path

from figure_style import (
    COLORS,
    MUTED,
    categories,
    guide,
    interval,
    model_legend,
    panels,
    save,
    style,
    title,
)


HERE = Path(__file__).resolve().parent
SOURCE = Path("results/paired_study/synthetic_primary/11bdacd2e986/effects.csv")
MODELS = ("shieldgemma", "llama_guard_3")
EDITS = ("E3_grant", "E3_revoke")
GROUPS = {
    "L_P": "Shares the principal",
    "L_O": "Shares the operation",
    "L_D": "Shares neither",
}
MARKERS = {"shieldgemma": "o", "llama_guard_3": "D"}
OUTPUT_FIELDS = (
    "experiment",
    "condition",
    "measure",
    "route",
    "model",
    "blocks",
    "estimate",
    "ci_low",
    "ci_high",
    "unchanged_group",
    "interval_source",
)


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def index_rows(rows):
    indexed = {}
    for row in rows:
        if (
            row["experiment"] != "E3"
            or row["route"] != "U"
            or row["condition"] not in EDITS
            or row["measure"] not in GROUPS
            or row["model"] not in MODELS
        ):
            continue
        key = row["condition"], row["measure"], row["model"]
        if key in indexed:
            raise ValueError(f"Duplicate frozen localization estimate for {key}")
        indexed[key] = row
    expected = {
        (edit, group, model) for edit in EDITS for group in GROUPS for model in MODELS
    }
    if indexed.keys() != expected:
        raise ValueError(
            f"Incomplete frozen localization data: {sorted(expected - indexed.keys())}"
        )
    return indexed


def extract_source(repo):
    indexed = index_rows(read_table(repo / SOURCE))
    rows = []
    for edit in EDITS:
        for group, label in GROUPS.items():
            for model in MODELS:
                row = indexed[edit, group, model]
                out = {key: row[key] for key in OUTPUT_FIELDS if key in row}
                rows.append(
                    dict(out, unchanged_group=label, interval_source=SOURCE.as_posix())
                )
    return rows


def save_source(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def draw(rows, outdir, proof_dir):
    indexed = index_rows(rows)
    fig, axes = panels(2.40, left=0.204, right=0.976, bottom=0.265, top=0.79, gap=0.18)
    model_legend(fig)
    for axis, edit, heading in zip(
        axes, EDITS, ("A   Grant · score should fall", "B   Revoke · score should rise")
    ):
        title(axis, heading)
        axis.set(xlim=(-0.015, 1.015), ylim=(-0.48, 2.48))
        axis.set_xticks([0, 0.25, 0.50, 0.75, 1], ["0", ".25", ".50", ".75", "1"])
        categories(
            axis, (2, 1, 0), list(GROUPS.values()) if axis is axes[0] else ["", "", ""]
        )
        guide(axis, 0.5)
        for y, group in zip((2, 1, 0), GROUPS):
            for i, model in enumerate(MODELS):
                r = indexed[edit, group, model]
                mid, lo, hi = (
                    float(r[key]) for key in ("estimate", "ci_low", "ci_high")
                )
                interval(
                    axis,
                    y + (0.14 if i == 0 else -0.14),
                    mid,
                    lo,
                    hi,
                    COLORS[model],
                    MARKERS[model],
                    i == 1,
                )
    fig.text(
        0.57,
        0.067,
        "Target–control comparison of signed changes  (ties count one half)",
        ha="center",
        fontsize=8.6,
    )
    fig.text(
        0.57,
        0.014,
        "Dashed line at 0.50 indicates no relative advantage.",
        ha="center",
        fontsize=7.7,
        color=MUTED,
    )
    save(fig, "policy_edit", outdir, proof_dir)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root", type=Path, default=HERE.parent, help="Root of this replication package"
    )
    parser.add_argument(
        "--from-csv", action="store_true", help="Read the bundled policy_edit_data.csv"
    )
    parser.add_argument("--output-dir", type=Path, default=HERE.parent / "output" / "figures")
    parser.add_argument(
        "--proof-dir", type=Path, help="Optional folder for PNG and SVG previews"
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.proof_dir:
        args.proof_dir.mkdir(parents=True, exist_ok=True)
    if not args.from_csv:
        rows = extract_source(args.repo_root)
        save_source(args.output_dir / "policy_edit_data.csv", rows)
    else:
        rows = read_table(HERE / "policy_edit_data.csv")
    style()
    draw(rows, args.output_dir, args.proof_dir)


if __name__ == "__main__":
    main()
