"""Reproduce the secondary queue and policy-edit summaries from frozen predictions."""

import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
TAG = "11bdacd2e986"
SEED = 20261202
REPLICATES = 10000


def queue_checks(root):
    folder = root / "new_review_queues" / TAG
    fixed = pd.read_csv(folder / "fixed.csv")
    archived = pd.read_csv(folder / "estimates.csv")
    rows = []
    for setting in ("openfga_2048", "openfga_8192"):
        population = fixed[fixed.condition.eq(setting)]
        for (model, quota), group in population.groupby(["model", "pct"]):
            queues = group[group.route.eq("U")].set_index("queue").sort_index()
            seed_key = f"{SEED}|workflows|openfga|" + ",".join(queues.index)
            seed = int(hashlib.sha256(seed_key.encode()).hexdigest()[:16], 16)
            n = len(queues)
            weights = np.random.default_rng(seed).multinomial(n, np.full(n, 1 / n), size=REPLICATES)
            slots = queues.reviews.to_numpy()
            draw_slots = weights @ slots
            valid = draw_slots > 0
            prefix = dict(setting=setting, model=model, quota=quota, independent_units=n)

            def record(metric, comparison, value, draws=None):
                low, high = (np.nan, np.nan) if draws is None else np.quantile(draws, [0.025, 0.975])
                rows.append(dict(**prefix, metric=metric, comparison=comparison, estimate=value,
                                 low=low, high=high))

            per_queue = group.pivot(index="queue", columns="route", values="tp").reindex(queues.index)
            per_queue["random"] = slots * queues.restricted / queues.n
            per_queue["M-U"] = per_queue.M - per_queue.U
            per_queue["M-F"] = per_queue.M - per_queue.F
            per_queue["U-F"] = per_queue.U - per_queue.F
            for route in ("W", "M", "U", "F"):
                per_queue[route + "-random"] = per_queue[route] - per_queue["random"]
            for comparison, values in per_queue.items():
                total = values.sum()
                draws = weights @ values.to_numpy()
                record("detections", comparison, total, draws)
                record("slot_weighted_precision", comparison, total / slots.sum(), draws[valid] / draw_slots[valid])
                if comparison in ("M-U", "U-F"):
                    original = archived.query(
                        "condition == @setting and model == @model and pct == @quota "
                        "and route == @comparison and metric == 'tp' and prevalence.isna()"
                    )
                    assert len(original) == 1
                    expected = original[["estimate", "ci_low", "ci_high"]].iloc[0]
                    np.testing.assert_allclose([total, *np.quantile(draws, [.025, .975])], expected)
            record("total_slots", "all", slots.sum(), draw_slots)
            for comparison in ("M-U", "U-F"):
                contributions = per_queue.loc[slots > 0, comparison]
                leave_one = contributions.sum() - contributions
                for stat, value in {
                    "nonempty_workflows": len(contributions),
                    "positive_workflows": sum(contributions > 1e-9),
                    "tied_workflows": sum(abs(contributions) <= 1e-9),
                    "negative_workflows": sum(contributions < -1e-9),
                    "leave_one_min": leave_one.min(),
                    "leave_one_max": leave_one.max(),
                    "largest_contribution": contributions.max(),
                    "slots_at_largest_contribution": queues.at[contributions.idxmax(), "reviews"],
                }.items():
                    record(stat, comparison, value)
    return rows


def binding_checks(root):
    pairs = pd.read_parquet(root / "e3_diagnostics" / TAG / "paired_decisions.parquet")
    targets = pairs.query("operating_point == 'pilot' and edit_group == 'T'").copy()
    targets["correct_switch"] = targets.old_decision.eq(targets.old_gold) & targets.new_decision.eq(targets.gold)
    rows = []
    for (model, condition, route), g in targets.groupby(["model", "condition", "route"]):
        grouped = g.groupby("superblock_id").correct_switch
        assert grouped.ngroups == 48 and grouped.size().eq(8).all()
        for metric, value in (("correct_switches", g.correct_switch.sum()),
                              ("bindings_with_correct_switch", grouped.any().sum())):
            rows.append(dict(setting=condition, model=model, comparison=route, metric=metric,
                             estimate=value, independent_units=grouped.ngroups))
    # Absolute movement of the affected requests uses the original, unrounded scores.
    scores = pd.read_parquet(root / "analysis_inputs" / TAG / "synthetic_records.parquet",
                             columns=["model", "condition", "source_record_id", "superblock_id", "edit_group", "U"])
    guard = scores[scores.model.eq("shieldgemma")]
    old = guard.loc[guard.condition.eq("archived_json"), ["source_record_id", "U"]].rename(columns={"U": "old_U"})
    for condition, sign in (("E3_grant", -1), ("E3_revoke", 1)):
        edited = guard.loc[guard.condition.eq(condition) & guard.edit_group.eq("T")]
        matched = edited.merge(old, on="source_record_id", how="left", validate="one_to_one")
        assert len(matched) == 384 and matched.groupby("superblock_id").size().eq(8).all()
        assert matched[["U", "old_U"]].notna().all().all()
        drift = sign * (matched.U - matched.old_U)
        for metric, flag in (("toward", drift > 0), ("tied", drift == 0), ("away", drift < 0)):
            rows.append(dict(setting=condition, model="shieldgemma", comparison="U", metric=metric,
                             estimate=int(flag.sum()), independent_units=matched.superblock_id.nunique()))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=HERE.parent)
    parser.add_argument("--output", type=Path, default=HERE.parent / "output" / "figures" / "revision_checks.csv")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    study = args.repo_root / "results" / "paired_study"
    pd.DataFrame(queue_checks(study) + binding_checks(study)).to_csv(args.output, index=False)
