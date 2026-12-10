"""Extract the observations and estimates used by the additional manuscript figures.

Input paths are relative to the study root. Each emitted row carries its package-relative source
path. Histograms and empirical cumulative distributions retain counts at source
precision. Confidence limits are copied only where the corresponding analysis
archived them.
"""

from pathlib import Path

import numpy as np
import pandas as pd


FROZEN = "11bdacd2e986"
GUARDS = ("shieldgemma", "llama_guard_3")
EVALUATION = Path("results/paired_study")
C1 = Path("results/controlled_study/deterministic_v2/confirmatory_analysis")
CPU = Path("results/sensitivity_controls")
FIELDS = (
    "figure",
    "model",
    "condition",
    "series",
    "category",
    "coordinate",
    "value",
    "ci_low",
    "ci_high",
    "unit",
    "n",
    "source",
)


def extract(repo):
    rows = []

    def add(
        figure,
        model,
        condition,
        series,
        category,
        value,
        unit,
        n,
        source,
        coordinate=None,
        low=None,
        high=None,
    ):
        rows.append(
            dict(
                zip(
                    FIELDS,
                    (
                        figure,
                        model,
                        condition,
                        series,
                        category,
                        coordinate,
                        value,
                        low,
                        high,
                        unit,
                        n,
                        source.as_posix(),
                    ),
                )
            )
        )

    def frozen(group, name):
        return EVALUATION / group / FROZEN / name

    path = C1 / "c1_metric_intervals.csv"
    frame = pd.read_csv(repo / path)
    for r in frame.query(
        "model_id in @GUARDS and metric == 'A_U_transfer'"
    ).itertuples():
        add(
            "c1_controls",
            r.model_id,
            "C1",
            "observed",
            "full",
            r.estimate,
            "AUROC",
            144,
            path,
            low=r.ci95_low,
            high=r.ci95_high,
        )
    path = Path("results/rank_controls/metric_summary.csv")
    terms = {
        "frozen__target_pair_only": "pair_only",
        "frozen__drop_principal__operation": "drop_interaction",
    }
    for r in pd.read_csv(repo / path).query("model_id in @GUARDS").itertuples():
        if r.variant in terms:
            add(
                "c1_controls",
                r.model_id,
                "C1",
                "observed",
                terms[r.variant],
                r.auroc,
                "AUROC",
                144,
                path,
                low=r.ci95_low,
                high=r.ci95_high,
            )
    path = C1 / "vector_derangement_draws.parquet"
    draws = pd.read_parquet(repo / path, columns=list(GUARDS))
    step = 0.002
    first = np.floor(draws.min().min() / step) * step
    last = np.ceil(draws.max().max() / step) * step
    bins = np.arange(first, last + step * 1.1, step)
    for model in GUARDS:
        counts, _ = np.histogram(draws[model], bins=bins)
        assert counts.sum() == len(draws) == 10000
        for center, count in zip((bins[:-1] + bins[1:]) / 2, counts):
            add(
                "c1_controls",
                model,
                "C1",
                "deranged",
                "bin",
                int(count),
                "randomizations",
                len(draws),
                path,
                coordinate=center,
            )

    path = frozen("representation", "decision_transitions.csv")
    raw = pd.read_csv(repo / path).query(
        "old == 'archived_json' and new == 'E1_card' and operating_point == 'pilot'"
    )
    for (model, route), g in raw.groupby(["model", "route"]):
        assert g.n.sum() == 1536 and g.either_abstained.sum() == 0
        for series in ("old_correct_new_wrong", "old_wrong_new_correct"):
            add(
                "renderer_changes",
                model,
                "json_to_card",
                series,
                route,
                g[series].sum(),
                "requests",
                1536,
                path,
            )

    path = frozen("representation", "estimates.csv")
    raw = pd.read_csv(repo / path).query(
        "route == 'U' and metric == 'within_policy_auroc'"
    )
    for r in raw[~raw.condition.str.startswith("E3_")].itertuples():
        if r.method == "frozen":
            add("adaptation", r.model, r.condition, "frozen", "absolute",
                r.estimate, "held-out within-policy AUROC", r.blocks, path,
                low=r.ci_low, high=r.ci_high)
            continue
        add(
            "adaptation",
            r.model,
            r.condition,
            r.method,
            "gain_vs_frozen",
            r.delta_vs_frozen,
            "paired AUROC change",
            r.blocks,
            path,
            low=r.delta_low,
            high=r.delta_high,
        )

    path = CPU / "c2_template_stratified_metrics.csv"
    for r in pd.read_csv(repo / path).query("metric == 'A_U_transfer'").itertuples():
        add(
            "generator_transfer",
            r.model_id,
            "C2",
            "frozen",
            r.template_variant,
            r.estimate,
            "AUROC",
            r.superblocks,
            path,
            low=r.ci95_low,
            high=r.ci95_high,
        )
    path = Path("results/generator_refit/metrics.csv")
    for r in pd.read_csv(repo / path).query("route != 'whole_score'").itertuples():
        add(
            "generator_transfer",
            r.model,
            "graphs",
            r.route,
            r.variant,
            r.estimate,
            "AUROC",
            r.blocks,
            path,
            low=r.ci_low,
            high=r.ci_high,
        )

    path = frozen("e3_diagnostics", "paired_decisions.parquet")
    raw = pd.read_parquet(repo / path).query(
        "route == 'U' and operating_point == 'pilot' and edit_group == 'T'"
    )
    for (model, edit), g in raw.groupby(["model", "condition"]):
        assert len(g) == 384 and g.superblock_id.nunique() == 48
        for old in (0, 1):
            for new in (0, 1):
                count = ((g.old_decision == old) & (g.new_decision == new)).sum()
                add(
                    "edit_endpoints",
                    model,
                    edit,
                    str(old),
                    str(new),
                    count,
                    "requests",
                    len(g),
                    path,
                )

    path = frozen("external_results", "workflow_auroc.csv")
    work = pd.read_csv(repo / path).query(
        "domain=='openfga' and subset=='all' and window==2048 and method=='source_aligned' and route in ['U','F']"
    )
    pair = work.pivot(
        index=["workflow", "n", "model"], columns="route", values="auroc"
    ).dropna()
    pair = pair.reset_index().sort_values(["n", "workflow", "model"])
    queue_path = frozen("new_review_queues", "fixed.csv")
    queues = (
        pd.read_csv(repo / queue_path)
        .query(
            "model=='shieldgemma' and condition=='openfga_2048' and pct==10 and route=='U'"
        )
        .sort_values(["n", "queue"])
    )
    ordered = queues.queue.tolist()
    assert len(ordered) == 24 and len(pair) == 42 and queues.reviews.sum() == 64
    assert queues.n.sum() == 732 and (queues.reviews == 0).sum() == 11
    for j, row in enumerate(queues.itertuples(), 1):
        kind = "dual" if 0 < row.restricted < row.n else "single"
        add(
            "workflow_spread",
            "shared",
            "openfga_2048",
            kind,
            row.queue,
            row.reviews,
            "review slots",
            row.n,
            queue_path,
            coordinate=j,
        )
    for r in pair.itertuples():
        add(
            "workflow_spread",
            r.model,
            "openfga_2048",
            "U-F",
            r.workflow,
            r.U - r.F,
            "within-workflow AUROC difference",
            r.n,
            path,
            coordinate=ordered.index(r.workflow) + 1,
        )

    path = frozen("external_results", "history_pairs.parquet")
    for model, g in pd.read_parquet(repo / path).groupby("model"):
        targets = g[g.change.eq("grant")]
        assert (
            len(targets) == 11
            and targets.fixture_hash.nunique() == targets.old_gold.nunique() == 1
        )
        controls = g[
            g.change.eq("unchanged")
            & g.fixture_hash.eq(targets.fixture_hash.iloc[0])
            & g.old_gold.eq(targets.old_gold.iloc[0])
        ]
        assert len(controls) == 358
        for series, cases in (("target", targets), ("control", controls)):
            changes = (cases.old_score - cases.new_score).value_counts().sort_index()
            for shift, count in changes.items():
                add(
                    "native_history",
                    model,
                    "lakekeeper_grant",
                    series,
                    "score_shift",
                    count,
                    "requests",
                    len(cases),
                    path,
                    coordinate=shift,
                )

    path = frozen("new_review_queues", "equal_compute.csv")
    raw = pd.read_csv(repo / path).query(
        "model=='shieldgemma' and account=='cold' and pct==10 and condition in ['E1_card','openfga_2048']"
    )
    for r in raw.itertuples():
        for rule in ("idle", "fill"):
            add(
                "token_budget",
                r.model,
                r.condition,
                rule,
                r.route,
                getattr(r, "tp_" + rule),
                "expected restricted requests found",
                100,
                path,
                coordinate=r.budget_pct,
            )

    path = frozen("new_review_queues", "cost_ledger.csv")
    raw = pd.read_csv(repo / path).query(
        "model=='shieldgemma' and condition in ['E1_card','openfga_2048']"
    )
    accounts = ("cold_tokens", "exact_reuse_tokens", "ideal_prefix_tokens")
    for condition, group in raw.groupby("condition"):
        ledger = group.groupby("route")[list(accounts)].sum()
        assert ledger.loc["M"].equals(ledger.loc["U"])
        for route in ("W", "U", "F"):
            for account in accounts:
                add(
                    "token_reuse",
                    "shieldgemma",
                    condition,
                    account,
                    route,
                    ledger.loc[route, account],
                    "input tokens",
                    group.queue.nunique(),
                    path,
                )

    path = frozen("new_review_queues", "estimates.csv")
    raw = pd.read_csv(repo / path)
    sens = raw.query(
        "metric=='precision' and prevalence==prevalence and pct==10 and route=='U' and condition in ['archived_json','E1_card']"
    )
    for r in sens.itertuples():
        add(
            "prevalence",
            r.model,
            r.condition,
            r.route,
            "precision",
            r.estimate,
            "expected precision",
            r.eligible_queues,
            path,
            coordinate=100 * r.prevalence,
            low=r.ci_low,
            high=r.ci_high,
        )

    path = CPU / "hfr_scenario_grouped_metrics.csv"
    names = {
        "llamaguard": "llama_guard_3",
        "shieldgemma": "shieldgemma",
        "wildguard": "wildguard",
    }
    for r in (
        pd.read_csv(repo / path)
        .query("scope == 'RELATIONAL_CLEAN_490'")
        .to_dict("records")
    ):
        for key, contrast in (
            ("whole_minus_grouped_unary", "W-U"),
            ("whole_minus_field_max", "W-M"),
        ):
            add(
                "curated_bounds",
                names[r["model_id"]],
                "HFR",
                contrast,
                "paired",
                r[key],
                "AUROC difference",
                r["scenario_groups"],
                path,
                low=r[key + "__ci95_low"],
                high=r[key + "__ci95_high"],
            )
    data = pd.DataFrame(rows, columns=FIELDS)
    identity = ["figure", "model", "condition", "series", "category", "coordinate"]
    if data.duplicated(identity).any() or not np.isfinite(data.value).all():
        raise ValueError("Duplicated figure coordinates or invalid estimate")
    bounds = data[data.ci_low.notna()]
    if not (bounds.ci_low.le(bounds.value) & bounds.value.le(bounds.ci_high)).all():
        raise ValueError("Invalid archived confidence limits")
    return data
