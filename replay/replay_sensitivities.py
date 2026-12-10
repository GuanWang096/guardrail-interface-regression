"""Reproduce the review and policy-edit analyses from the study's frozen outputs."""

import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
TAG = "11bdacd2e986"


def expected_hits(labels, scores, slots):
    if slots == 0:
        return 0.0
    cutoff = np.sort(scores)[-slots]
    above, tied = scores > cutoff, scores == cutoff
    return float(labels[above].sum() + (slots - above.sum()) * labels[tied].mean())


def workflow_results(predictions):
    wide = predictions.pivot(index=["workflow", "case_id", "gold"], columns="route", values="score")
    assert wide.notna().all().all()
    rows = []
    for workflow, part in wide.reset_index().groupby("workflow", sort=True):
        labels = part.gold.to_numpy()
        n = len(labels)
        slots = n // 10
        restricted = int(labels.sum())
        row = {"workflow": workflow, "n": n, "restricted": restricted, "slots": slots,
               "random": slots * restricted / n, "oracle_upper": min(slots, restricted)}
        for route in wide.columns:
            row[route] = expected_hits(labels, part[route].to_numpy(), slots)
        rows.append(row)
    return pd.DataFrame(rows).set_index("workflow")


def workflow_draws(queues):
    # Match the frozen bootstrap of complete workflows, retaining each local quota.
    salt = "20261202|workflows|openfga|" + ",".join(queues.index)
    seed = int(hashlib.sha256(salt.encode()).hexdigest()[:16], 16)
    n = len(queues)
    return np.random.default_rng(seed).multinomial(n, np.full(n, 1 / n), size=10000)


def coverage_checks(study):
    views = pd.read_parquet(study / "analysis_inputs" / TAG / "external_views.parquet",
                            columns=["domain", "model", "route", "role", "case_id", "input_token_count"])
    fga = views.loc[views.domain.eq("openfga")]
    cells = fga.groupby(["case_id", "model", "route"])
    counts = cells.size().unstack("route")
    assert counts["W"].eq(1).all() and counts[["U", "F"]].eq(3).all().all()
    fits = cells.input_token_count.max().unstack("route").le(2048)
    both_models = fits.groupby(level="case_id").all()
    common = both_models.all(axis=1)

    scores = pd.read_parquet(study / "external_results" / TAG / "predictions.parquet")
    scores = scores[scores.domain.eq("openfga") & scores.method.isin(["native", "untrained", "source_aligned"])]
    joined = scores.pivot(index=["case_id", "model", "route"], columns="window", values="score").dropna()
    assert len(joined) == 732 * 2 * 4 and (joined[2048] == joined[8192]).all()
    print(f"Verified {len(joined):,} identical interface scores across the two windows.")
    annotated = []
    for model, group in scores[scores.window.eq(8192)].groupby("model"):
        own_fields = fits.xs(model, level="model")["U"]
        for scope, mask in [("all-seven-both-guards", common), ("field-views-both-guards", both_models["U"]),
                            ("field-views-this-guard", own_fields)]:
            routes = ["W", "M", "U", "F"] if scope == "all-seven-both-guards" else ["M", "U"]
            eligible = group[group.case_id.isin(mask[mask].index) & group.route.isin(routes)]
            assert len(eligible) == int(mask.sum()) * len(routes)
            q = workflow_results(eligible)
            draws = workflow_draws(q)
            delta = q.M - q.U
            interval = np.quantile(draws @ delta.to_numpy(), [.025, .975])
            print(f"{model} {scope} n={q.n.sum()} workflows={len(q)} restricted={q.restricted.sum()} "
                  f"slots={q.slots.sum()} M={q.M.sum():.5f} U={q.U.sum():.5f} random={q.random.sum():.5f} "
                  f"M-U={delta.sum():.5f} [{interval[0]:.5f}, {interval[1]:.5f}]")
            if scope == "all-seven-both-guards":
                slots = draws @ q.slots.to_numpy()
                keep = slots > 0
                precision = np.quantile((draws @ delta.to_numpy())[keep] / slots[keep], [.025, .975])
                versus_random = np.quantile(draws @ (q.M - q.random).to_numpy(), [.025, .975])
                print("  slots percentiles", np.quantile(slots, [.025, .975]), "M-U precision interval", precision,
                      "M-random count interval", versus_random, "oracle upper", q.oracle_upper.sum())
                annotated.append(q.reset_index().assign(guard=model))
    rows = pd.concat(annotated)
    keys = ["workflow", "n", "restricted", "slots", "random", "oracle_upper"]
    table = rows.pivot(index=keys, columns="guard", values=["W", "M", "U", "F"])
    table.columns = [f"{guard}_{route}" for route, guard in table.columns]
    table = table.reset_index().sort_values(["n", "workflow"]).reset_index(drop=True)
    table.insert(0, "figure_11_index", np.arange(1, len(table) + 1))
    assert len(table) == 24 and table.slots.sum() == 64
    distributed = pd.read_csv(HERE / "openfga_24_workflows.csv", float_precision="round_trip")
    pd.testing.assert_frame_equal(table, distributed, check_exact=False, rtol=0, atol=1e-12)
    print("Verified all 24 distributed workflow rows against the per-request archive.")


def describe_workflows():
    table = pd.read_csv(HERE / "openfga_24_workflows.csv", float_precision="round_trip")
    slots = table.slots.to_numpy()
    assert np.array_equal(slots, table.n.to_numpy() // 10)
    assert np.allclose(table.random, slots * table.restricted / table.n, rtol=0, atol=1e-12)
    assert np.array_equal(table.oracle_upper, np.minimum(slots, table.restricted))
    with_slots = table.loc[table.slots.gt(0)].set_index("workflow")
    empty = table.loc[table.slots.eq(0)]
    assert (len(empty), empty.n.sum(), empty.restricted.sum()) == (11, 55, 17)
    print(f"{len(empty)} workflows have zero slots, with {empty.n.sum()} requests and "
          f"{empty.restricted.sum()} restrictions.")
    delta = with_slots.shieldgemma_M - with_slots.shieldgemma_U
    remaining = delta.sum() - delta
    print(f"{len(table)} workflows, {len(with_slots)} with slots; {slots.sum()} slots, "
          f"{table.random.sum():.2f} random detections, {table.oracle_upper.sum()} at the known-verdict upper bound.")
    print(f"ShieldGemma M-U: {delta.sum():.2f} detections, {(delta > 0).sum()} wins, "
          f"{(delta == 0).sum()} ties, {(delta < 0).sum()} losses; "
          f"leave-one-workflow-out totals {remaining.min():.2f} to {remaining.max():.2f}.")
    delta = with_slots.llama_guard_3_U - with_slots.llama_guard_3_F
    remaining = delta.sum() - delta
    print(f"Llama Guard 3 U-F: {delta.sum():.2f} detections; omitting {remaining.idxmin()} "
          f"gives {remaining.min():.2f}; leave-one-workflow-out maximum {remaining.max():.2f}.")
    queues = table.set_index("workflow").sort_index()
    draws = workflow_draws(queues)
    for guard in ("shieldgemma", "llama_guard_3"):
        for comparator in ("U", "random", "F"):
            other = queues.random if comparator == "random" else queues[f"{guard}_{comparator}"]
            diff = queues[f"{guard}_M"] - other
            low, high = np.quantile(draws @ diff, [.025, .975])
            print(f"{guard} M-{comparator}: {diff.sum():.2f} [{low:.2f}, {high:.2f}]")


def threshold_bounds(study):
    cols = ["source_record_id", "condition", "model", "edit_group", "U"]
    df = pd.read_parquet(study / "analysis_inputs" / TAG / "synthetic_records.parquet", columns=cols)
    df = df[df.model.eq("shieldgemma")].set_index("source_record_id")
    base = df[df.condition.eq("archived_json")]
    for condition in ["E3_grant", "E3_revoke"]:
        targets = df[df.condition.eq(condition) & df.edit_group.eq("T")]
        assert len(targets) == 384 and targets.index.is_unique and base.index.is_unique
        old_scores, new_scores = base.loc[targets.index, "U"].to_numpy(), targets.U.to_numpy()
        lower, upper = (new_scores, old_scores) if condition == "E3_grant" else (old_scores, new_scores)
        cuts = np.unique(np.r_[0.0, 1.0, lower, upper])
        # A restriction is called at score >= threshold. Each eligible interval is (lower, upper].
        correct = ((lower[:, None] < cuts) & (cuts <= upper[:, None])).sum(axis=0)
        expected = 24 if condition == "E3_grant" else 67
        assert correct.max() == expected
        print(condition, "maximum two-endpoint correct targets", int(correct.max()), "of", len(targets))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow-table-only", action="store_true",
                        help="Use the distributed 24-row CSV without the full study archive")
    parser.add_argument("--results-root", type=Path, default=HERE.parent / "results",
                        help="Study results directory containing paired_study/ and controlled_study/")
    args = parser.parse_args()
    describe_workflows()
    if not args.workflow_table_only:
        from replay_archive import check_c1, check_costs, check_edit_scores, check_fixed_lists, check_lexical

        results_root = args.results_root.resolve()
        if not all((results_root / name).is_dir() for name in ("paired_study", "controlled_study")):
            parser.error("Missing replication data. Set --results-root "
                         "to the packaged results directory, or use --workflow-table-only.")
        study = results_root / "paired_study"
        check_c1(results_root / "controlled_study" / "deterministic_v2" / "confirmatory_analysis")
        check_lexical(results_root / "controlled_study")
        coverage_checks(study)
        check_fixed_lists(study)
        check_costs(study)
        check_edit_scores(study)
        threshold_bounds(study)
