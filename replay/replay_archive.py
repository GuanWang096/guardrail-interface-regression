"""Archive-backed checks called by replay_sensitivities.py. No model execution."""

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


TAG = "11bdacd2e986"
SEED = 20261202
ROUTES = ("W", "M", "U", "F")
MODELS = ("shieldgemma", "llama_guard_3")
HERE = Path(__file__).resolve().parent


def auc(scores, labels):
    """Probability that a restricted request beats a permitted one, splitting ties."""
    y = np.asarray(labels, dtype=bool)
    values = np.asarray(scores)
    negative = np.sort(values[~y])
    positive = values[y]
    assert len(negative) and len(positive) and np.isfinite(values).all()
    left = np.searchsorted(negative, positive, side="left")
    right = np.searchsorted(negative, positive, side="right")
    return (left + right).mean() / (2 * len(negative))


def check_c1(archive):
    # Reconstruct the point estimates from individual scores. The intervals and
    # null tails use the original paired stratified block draws, without refitting.
    draws = pd.read_parquet(archive / "cluster_bootstrap_draws.parquet")
    assert len(draws) == 10000
    scores = {}
    for model in (*MODELS, "llama_3_1_instruct", "gemma_2_instruct"):
        frame = pd.read_parquet(archive / f"semantic_scores__{model}.parquet",
                                filters=[("cohort_id", "==", "C1_INDEPENDENT_SEMANTIC_REPLICATION")])
        strata = frame.groupby("stratum_id")
        assert len(frame) == 4608 and strata.ngroups == 6 and strata.superblock_id.nunique().eq(24).all()
        for method in ("A_U_transfer", "A_Fmax"):
            point = np.mean([auc(group[method + "_score"], group.gold_label) for _, group in strata])
            scores[model, method] = (point, draws[f"{model}__{method}"].to_numpy())
    chance = (0.5, 0.5)
    sg = scores["shieldgemma", "A_U_transfer"]
    lg = scores["llama_guard_3", "A_U_transfer"]
    contrasts = [(lg, chance), (sg, chance), (lg, scores["llama_3_1_instruct", "A_U_transfer"]),
                 (sg, scores["gemma_2_instruct", "A_U_transfer"]), (lg, scores["llama_guard_3", "A_Fmax"]),
                 (sg, scores["shieldgemma", "A_Fmax"])]
    values, raw_p = [], []
    for (left, ldraw), (right, rdraw) in contrasts:
        diff, dist = left - right, ldraw - rdraw
        values.append([diff, *np.quantile(dist, [.025, .975])])
        raw_p.append((1 + np.count_nonzero(dist - diff >= diff)) / (len(dist) + 1))
    order = np.argsort(raw_p, kind="stable")
    adjusted = np.zeros(len(raw_p))
    decreasing = np.arange(len(order), 0, -1)
    adjusted[order] = np.minimum(1, np.maximum.accumulate(decreasing * np.asarray(raw_p)[order]))
    report = pd.read_csv(HERE / "c1_holm.csv", float_precision="round_trip")
    original = pd.read_csv(archive / "primary_holm_tests.csv", float_precision="round_trip")
    pd.testing.assert_frame_equal(report, original)
    np.testing.assert_allclose(np.column_stack([values, raw_p, adjusted]),
                               report[["estimate", "ci95_low", "ci95_high", "p_one_sided_centered", "p_holm"]],
                               rtol=0, atol=2e-15)
    print("Verified all six C1 effects from within-stratum scores, and all intervals and Holm tests "
          "from 10,000 archived paired draws.")


def check_lexical(archive):
    lexical = pd.read_parquet(archive / "order2_confirmatory_v2" / "pre_score_candidate_v2" /
                              "lexical_oof_diagnostics.parquet")
    key = pd.read_parquet(archive / "deterministic_v2" / "confirmatory_analysis" /
                          "semantic_scores__llama_3_1_instruct.parquet",
                          columns=["record_id", "cohort_id", "template_variant"])
    matched = lexical.merge(key, on=["record_id", "cohort_id"], validate="many_to_one")
    assert len(matched) == len(lexical)
    for (renderer, baseline), group in matched.groupby(["template_variant", "baseline_id"]):
        strata = group.groupby("stratum_id")
        assert strata.ngroups == 6
        score = np.mean([auc(part.oof_score, part.gold_label) for _, part in strata])
        print(f"{renderer} {baseline}: {len(group)} requests, {group.superblock_id.nunique()} blocks, AUROC {score:.4f}.")


def block_draws(index):
    # The original RNG sampled eight blocks within each of six sorted strata.
    rng = np.random.default_rng(SEED)
    weights = np.zeros((10000, len(index)), dtype=int)
    strata = index.get_level_values("stratum_id")
    assert len(index) == 48 and strata.value_counts().eq(8).all()
    for name in sorted(set(strata)):
        cols = np.flatnonzero(strata == name)
        sample = rng.integers(0, len(cols), size=(len(weights), len(cols)))
        for position, col in enumerate(cols):
            weights[:, col] = (sample == position).sum(axis=1)
    return weights


def check_edit_scores(study):
    archive = study / "e3_diagnostics" / TAG
    source = pd.read_parquet(study / "analysis_inputs" / TAG / "synthetic_records.parquet")
    thresholds = pd.read_csv(study / "design" / "pilot_thresholds.csv").set_index(["model", "route"])
    outcomes = pd.read_csv(archive / "threshold_outcomes.csv")
    outcomes = outcomes.query("operating_point == 'pilot' and scope == 'edit_group'")
    outcomes = outcomes.set_index(["model", "condition", "route", "cohort", "measure"]).numerator
    intervals = pd.read_csv(archive / "drift_and_localization.csv").query("measure == 'four_group_interaction'")
    intervals = intervals.set_index(["model", "condition", "route", "scale"])
    stale = pd.read_csv(study / "design" / "e3_stale_summary.csv").query("metric == 'old_score_new_gold'")
    stale = stale.set_index(["model", "condition", "route"])
    for model in MODELS:
        rows = source[source.model.eq(model)]
        old = rows[rows.condition.eq("archived_json")].set_index("source_record_id").sort_index()
        for condition, sign in (("E3_grant", -1), ("E3_revoke", 1)):
            new = rows[rows.condition.eq(condition)].set_index("source_record_id").sort_index()
            assert len(new) == len(old) == 1536 and new.index.is_unique and new.index.equals(old.index)
            assert new.old_gold.equals(old.gold) and new.superblock_id.equals(old.superblock_id)
            block = ["stratum_id", "superblock_id"]
            matched = new.groupby([*block, "background", "edit_group"]).size()
            assert len(matched) == 48 * 8 * 4 and matched.eq(1).all()
            target = new.edit_group.eq("T")
            assert (new.gold - old.gold).equals(sign * target.astype(int))
            blocks = new.groupby(block, sort=True)
            idx = blocks.size().index
            draws = block_draws(idx)
            for route in ROUTES:
                key = (model, condition, route)
                old_score, new_score = old[route], new[route]
                stale_aucs = [auc(old_score.loc[part.index], part.gold) for _, part in blocks]
                columns = {"stale": stale_aucs}
                benchmark = [stale.loc[key]]
                for scale in ("probability", "logit"):
                    before, after = old_score, new_score
                    if scale == "logit":
                        def log_odds(score):
                            p = score.clip(1e-6, 1 - 1e-6)
                            return np.log(p / (1 - p))
                        before, after = log_odds(before), log_odds(after)
                    change = new[block + ["edit_group"]].assign(d=sign * (after - before))
                    g = change.groupby([*block, "edit_group"]).d.mean().unstack().loc[idx]
                    columns[scale] = g["T"] - g["P"] - g["O"] + g["D"]
                    benchmark.append(intervals.loc[(*key, scale)])
                estimates = pd.DataFrame(columns, index=idx).to_numpy()
                simulated = (draws @ estimates) / len(idx)
                result = np.column_stack([estimates.mean(axis=0), np.quantile(simulated, [.025, .975], axis=0).T])
                expected = pd.DataFrame(benchmark)[["estimate", "ci_low", "ci_high"]]
                np.testing.assert_allclose(result, expected, atol=2e-13, rtol=0)
                if route == "M":
                    continue  # The field maximum has no frozen pilot threshold.
                cut = float.fromhex(thresholds.at[(model, route), "threshold_hex"])
                prediction, updated = old_score >= cut, new_score >= cut
                old_ok, new_ok, carry = prediction == old.gold, updated == new.gold, prediction == new.gold
                for group in ("T", "P", "O", "D"):
                    mask = new.edit_group.eq(group)
                    flags = {"old_correct": old_ok, "new_correct": new_ok, "both_correct": old_ok & new_ok,
                             "old_correct_to_false_allow": old_ok & ~new_ok & ~updated,
                             "old_correct_to_false_deny": old_ok & ~new_ok & updated}
                    for metric, flag in flags.items():
                        assert int((mask & flag).sum()) == outcomes.loc[(*key, group, metric)]
                    if model == "shieldgemma" and route == "U" and group != "T":
                        print(f"  {condition} control {group}: {int((mask & old_ok & ~new_ok).sum())}/"
                              f"{int((mask & old_ok).sum())} old-correct requests acquired an error.")
                assert (carry[target] == ~old_ok[target]).all() and carry[~target].equals(old_ok[~target])
                loss = ~target & old_ok & ~new_ok
                print(f"{model} {condition} {route}: targets carry/rescore/both/old correct "
                      f"{carry[target].sum()}/{new_ok[target].sum()}/{(old_ok & new_ok & target).sum()}/"
                      f"{old_ok[target].sum()}, all carry/rescore {carry.sum()}/{new_ok.sum()}, "
                      f"new control false permits/denials {(loss & ~updated).sum()}/{(loss & updated).sum()}")
    print("Verified four-group interaction estimates on both scales and stale-score AUROCs, "
          "including all pointwise intervals in the E3 diagnostic table.")


def check_fixed_lists(study):
    rows = pd.read_parquet(study / "new_review_queues" / TAG / "memberships.parquet",
                           filters=[("condition", "==", "openfga_2048")])
    predictions = pd.read_parquet(study / "external_results" / TAG / "predictions.parquet",
                                  filters=[("domain", "==", "openfga"), ("window", "==", 2048)])
    predictions = predictions[predictions.method.isin(["native", "source_aligned", "untrained"])]
    merged = rows.merge(predictions, left_on=["record_id", "queue", "route", "model"],
                        right_on=["case_id", "workflow", "route", "model"], validate="one_to_one")
    assert len(merged) == len(rows) == len(predictions) == 732 * 2 * 4
    assert merged.score_x.equals(merged.score_y) and (merged.y == merged.gold).all()
    integer_lists = {"shieldgemma": [23, 26, 13, 27], "llama_guard_3": [31, 36, 31, 29]}
    for model in MODELS:
        hits, divided = [], []
        for route in ROUTES:
            hit_count = tie_slots = slots = 0
            for _, group in rows[rows.model.eq(model) & rows.route.eq(route)].groupby("queue"):
                k = len(group) // 10
                slots += k
                group = group.assign(tie=[hashlib.sha256(f"{SEED}|openfga|{rid}".encode()).hexdigest()
                                          for rid in group.record_id]).sort_values(["score", "tie"], ascending=[False, True])
                selected = np.arange(len(group)) < k
                assert np.array_equal(selected, group.selected_10)
                fraction = np.zeros(len(group))
                if k:
                    cut = group.score.iloc[k - 1]
                    above, tied = group.score > cut, group.score == cut
                    remaining = k - int(above.sum())
                    fraction[above] = 1
                    fraction[tied] = remaining / tied.sum()
                    if remaining < tied.sum():
                        tie_slots += remaining
                np.testing.assert_allclose(fraction, group.fraction_10, rtol=0, atol=1e-15)
                hit_count += int(group.y[selected].sum())
            assert slots == 64
            hits.append(hit_count)
            divided.append(tie_slots)
        assert hits == integer_lists[model] and divided[1] == (46 if model == "shieldgemma" else 62)
        print(f"{model} in W/M/U/F order: integer detections {hits}, slots allocated within cutoff ties {divided}.")


def check_costs(study):
    archive = study / "new_review_queues" / TAG
    orders = pd.read_parquet(archive / "cost_orders.parquet",
                             filters=[("condition", "==", "openfga_2048"), ("account", "==", "cold"),
                                      ("pct", "==", 10), ("budget_pct", "==", 100)])
    ledger = pd.read_csv(archive / "cost_ledger.csv")
    expected = pd.read_csv(archive / "equal_compute.csv")
    expected = expected.query("condition=='openfga_2048' and account=='cold' and pct==10 and budget_pct==100")
    metrics = ["budget_tokens", "scored", "tp_idle"]
    assert orders.groupby(["model", "route"]).order.nunique().eq(100).all() and orders.reviews_idle.eq(64).all()
    averages = orders.groupby(["model", "route"])[metrics].mean()
    np.testing.assert_allclose(averages, expected.set_index(["model", "route"]).loc[averages.index, metrics])
    direct_budget = ledger.query("condition=='openfga_2048' and route=='W'").groupby("model").cold_tokens.sum()
    for (model, route), row in averages.iterrows():
        assert row.budget_tokens == direct_budget[model]
        print(f"{model} {route} at one direct-pass budget: {row.scored:.2f} scored, {row.tp_idle:.2f} detections.")
    field = ledger[ledger.route.eq("U") & ledger.condition.isin(["E1_card", "openfga_2048"])]
    print(field.groupby(["condition", "model"])[["cold_tokens", "exact_reuse_tokens", "ideal_prefix_tokens"]].sum().to_string())
    hfr = pd.read_csv(study / "e5" / "full_cost_ledger.csv").query("source=='HFR' and route in ['W','U']")
    print("HFR cold input tokens by guard and route:", hfr.groupby(["model", "route"]).cold_tokens.sum().to_dict())
