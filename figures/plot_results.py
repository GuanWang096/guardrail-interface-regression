"""Redraw the format-transfer and review-budget figures. The default extracts the plotted rows from the packaged result tables. Pass --from-csv to use the accompanying plotting table."""

import argparse
import csv
import json
from pathlib import Path

from figure_style import (
    BLUE,
    COLORS,
    MUTED,
    plt,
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
FROZEN = "11bdacd2e986"
STUDY = Path("results/paired_study")
MODELS = ("shieldgemma", "llama_guard_3")
COHORTS = ("archived_json", "E1_card", "openfga_2048", "openfga_8192")
MARKERS = {"shieldgemma": "o", "llama_guard_3": "D"}
FIELDS = (
    "figure",
    "contrast",
    "model",
    "units",
    "estimate",
    "ci_low",
    "ci_high",
    "resampling_units",
    "unit_count",
    "queue_count",
    "cohort_requests",
    "review_slots",
    "interval_source",
)


def read_table(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def select_one(rows, **criteria):
    matches = [row for row in rows if all(row[k] == v for k, v in criteria.items())]
    if len(matches) != 1:
        raise ValueError(f"Expected one row for {criteria}, found {len(matches)}")
    return matches[0]


def extract_source(repo):
    synthetic_path = STUDY / "synthetic_primary" / FROZEN / "effects.csv"
    queue_path = STUDY / "new_review_queues" / FROZEN / "estimates.csv"
    synthetic = read_table(repo / synthetic_path)
    queues = read_table(repo / queue_path)
    synthetic_design = json.loads(
        (repo / synthetic_path.with_name("manifest.json")).read_text("utf-8")
    )
    rows = []

    def add(figure, contrast, row, units, clusters, count, qs, n, slots, source):
        rows.append(
            dict(
                figure=figure,
                contrast=contrast,
                model=row["model"],
                units=units,
                estimate=row["estimate"],
                ci_low=row["ci_low"],
                ci_high=row["ci_high"],
                resampling_units=clusters,
                unit_count=count,
                queue_count=qs,
                cohort_requests=n,
                review_slots=slots,
                interval_source=source.as_posix(),
            )
        )

    # The denominator covers the whole window; only the dual-class workflows
    # enter a workflow-macro AUROC. All workflows enter the review counts.
    def queue_size(condition, model, metric):
        return select_one(
            queues,
            condition=condition,
            model=model,
            route="U",
            pct="10",
            prevalence="",
            metric=metric,
        )

    for model in MODELS:
        for key, exp, condition, measure, route in (
            (
                "role_card_minus_json",
                "E1",
                "card_minus_json",
                "difference_in_U_minus_F",
                "U-F",
            ),
            (
                "literal_minus_alias",
                "E2",
                "json_literal_minus_alias",
                "auroc_difference",
                "U",
            ),
        ):
            row = select_one(
                synthetic,
                experiment=exp,
                condition=condition,
                measure=measure,
                route=route,
                model=model,
            )
            add(
                "effects",
                key,
                row,
                "AUROC (0-1 scale)",
                "synthetic_policy_block",
                row["blocks"],
                "",
                synthetic_design["distinct_source_requests"],
                "",
                synthetic_path,
            )
    from revision_checks import queue_checks

    # Use the same paired workflow draws for a route and its within-workflow random comparator.
    for item in queue_checks(repo / STUDY):
        if (item["setting"] != "openfga_2048" or item["quota"] != 10
                or item["metric"] != "detections"):
            continue
        comparison = item["comparison"]
        if not (comparison.endswith("-random") or comparison in ("M-U", "M-F", "random")):
            continue
        row = dict(model=item["model"], estimate=item["estimate"], ci_low=item["low"], ci_high=item["high"])
        slots = int(float(queue_size("openfga_2048", item["model"], "reviews")["estimate"]))
        requests = int(float(queue_size("openfga_2048", item["model"], "n")["estimate"]))
        panel = "review_pair" if comparison in ("M-U", "M-F") else "review_random"
        add(panel, comparison, row, "expected restricted requests", "workflow",
            item["independent_units"], item["independent_units"], requests, slots,
            STUDY / "new_review_queues" / FROZEN / "fixed.csv")

    for cohort in COHORTS:
        row = select_one(
            queues,
            condition=cohort,
            model="shieldgemma",
            pct="10",
            route="U-F",
            prevalence="",
            metric="tp",
        )
        requests = int(float(queue_size(cohort, "shieldgemma", "n")["estimate"]))
        slots = int(float(queue_size(cohort, "shieldgemma", "reviews")["estimate"]))
        if cohort.startswith("openfga_"):
            unit, count = "workflow", row["eligible_queues"]
        else:
            unit, count = "synthetic_policy_block", synthetic_design["matched_blocks"]
        add(
            "review_budget",
            cohort,
            row,
            "expected restricted requests",
            unit,
            count,
            row["eligible_queues"],
            requests,
            slots,
            queue_path,
        )
    return rows


def save_source(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def draw_effects(rows, output, proof_dir):
    fig, axis = plt.subplots(figsize=(3.47, 2.02))
    fig.subplots_adjust(left=0.38, right=0.96, bottom=0.25, top=0.84)
    model_legend(fig)
    for y, key in enumerate(("literal_minus_alias", "role_card_minus_json")):
        for i, model in enumerate(MODELS):
            r = select_one(rows, figure="effects", contrast=key, model=model)
            mid, low, high = (float(r[k]) for k in ("estimate", "ci_low", "ci_high"))
            interval(axis, y + (0.12 if i == 0 else -0.12), mid, low, high,
                     COLORS[model], MARKERS[model], bool(i))
    categories(axis, [0, 1], ["E2   ΔU (JSON)\nLiterals − aliases", "E1   Δ(U − F)\nCard − JSON"])
    axis.set(xlim=(-0.455, 0.12), ylim=(-0.43, 1.43), xlabel="Paired AUROC contrast")
    axis.set_xticks([-0.4, -0.2, 0, 0.1])
    guide(axis, 0)
    save(fig, "effects", output, proof_dir)


def draw_review_budget(rows, output, proof_dir):
    fig, (a, b) = panels(3.15, left=0.151, right=0.976, bottom=0.18, top=0.77, gap=0.75)
    a.set_title("A   ShieldGemma, U minus F", loc="left", pad=17, fontsize=9, weight="bold")
    b.set_title("B   OpenFGA at 2,048 tokens", loc="left", pad=17, fontsize=9, weight="bold")
    labels = []
    for y, (cohort, name) in enumerate(zip(reversed(COHORTS),
            ("OpenFGA 8,192", "OpenFGA 2,048", "Role card", "Canonical JSON"))):
        r = select_one(rows, figure="review_budget", contrast=cohort, model="shieldgemma")
        mid, low, high = (float(r[k]) for k in ("estimate", "ci_low", "ci_high"))
        interval(a, y, mid, low, high, BLUE)
        labels.append(f"{name}\n{r['review_slots']} slots")
    categories(a, range(4), labels)
    a.set(xlim=(-53, 83), ylim=(-0.52, 3.52))
    a.set_xticks([-40, 0, 40, 80])
    guide(a, 0)
    a.text(0.0, 1.03, "Field decoder minus focus · 10% quota", transform=a.transAxes,
           fontsize=7.5, color=MUTED, ha="left", va="bottom")
    slots_2048 = int(select_one(rows, figure="review_random", contrast="W-random", model="shieldgemma")["review_slots"])
    assert slots_2048 == 64, f"Expected 64 primary OpenFGA slots, got {slots_2048}"
    random_yield = float(select_one(rows, figure="review_random", contrast="random", model="shieldgemma")["estimate"])
    comparisons = [
        (0, "F-random", "Focus F − random"),
        (1, "U-random", "Field U − random"),
        (2, "M-random", "Max M − random"),
        (3, "W-random", "Whole W − random"),
        (4.45, "M-F", "Max M − Focus F"),
        (5.45, "M-U", "Max M − Field U"),
    ]
    for y, contrast, _ in comparisons:
        source = "review_pair" if contrast in ("M-U", "M-F") else "review_random"
        for i, model in enumerate(MODELS):
            r = select_one(rows, figure=source, contrast=contrast, model=model)
            mid, low, high = (float(r[k]) for k in ("estimate", "ci_low", "ci_high"))
            interval(b, y + (0.13 if i == 0 else -0.13), mid, low, high,
                     COLORS[model], MARKERS[model], bool(i))
    categories(b, [y for y, _, _ in comparisons], [label for _, _, label in comparisons])
    b.axhline(3.7, color="#ADB5BD", linewidth=0.65, zorder=1)
    b.set(xlim=(-29, 36), ylim=(-0.5, 5.97))
    b.set_xticks([-20, 0, 20])
    guide(b, 0)
    b.text(0.0, 1.03, f"{slots_2048} slots · random expectation {random_yield:.2f}",
           transform=b.transAxes, fontsize=7.5, color=MUTED, ha="left", va="bottom")
    model_legend(fig)
    fig.text(0.55, 0.038, "Difference in expected restricted requests found", ha="center", fontsize=8.7)
    save(fig, "review_budget", output, proof_dir)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=HERE.parent,
        help="Root of this replication package",
    )
    parser.add_argument(
        "--from-csv",
        action="store_true",
        help="Use source_data.csv beside this script even inside the repository",
    )
    parser.add_argument("--output-dir", type=Path, default=HERE.parent / "output" / "figures")
    parser.add_argument(
        "--proof-dir",
        type=Path,
        help="Optional folder for PNG and SVG previews",
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.proof_dir:
        args.proof_dir.mkdir(parents=True, exist_ok=True)
    if not args.from_csv:
        rows = extract_source(args.repo_root)
        save_source(args.output_dir / "source_data.csv", rows)
    else:
        rows = read_table(HERE / "source_data.csv")
    style()
    draw_effects(rows, args.output_dir, args.proof_dir)
    draw_review_budget(rows, args.output_dir, args.proof_dir)


if __name__ == "__main__":
    main()
