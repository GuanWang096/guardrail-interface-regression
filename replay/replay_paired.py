"""Recompute the paired format, alias and policy-edit tests from request scores."""
from collections.abc import Sequence
import numpy as np
import pandas as pd

from replay_common import SEED, STUDY, TAG, auc, compare_table, require


ROUTES = ("W", "M", "U", "F")
BOOTSTRAPS = 10000
METRIC = ["experiment", "condition", "measure", "route"]
E1 = ("E1", "card_minus_json", "difference_in_U_minus_F", "U-F")
E2 = ("E2", "json_literal_minus_alias", "auroc_difference", "U")
DIRECTIONS = {"E3_grant": -1, "E3_revoke": 1}
CONTROLS = ("D", "P", "O")
MODELS = ("shieldgemma", "llama_guard_3")


def null_centered_p(
    draws: np.ndarray | Sequence[float],
    *,
    estimate: float,
    boundary: float,
    alternative: str,
) -> float:
    values = np.asarray(draws, dtype=float)
    if values.ndim != 1 or len(values) == 0 or not np.isfinite(values).all():
        raise ValueError("bootstrap draws must be a non-empty finite vector")
    null_draws = values - float(estimate) + float(boundary)
    if alternative == "greater":
        extreme = int(np.count_nonzero(null_draws >= estimate))
    elif alternative == "less":
        extreme = int(np.count_nonzero(null_draws <= estimate))
    else:
        raise ValueError("alternative must be greater or less")
    return float((extreme + 1) / (len(values) + 1))


def _holm_adjust(p_values: np.ndarray) -> np.ndarray:
    order = np.argsort(p_values, kind="stable")
    adjusted = np.empty(len(p_values), dtype=float)
    running = 0.0
    total = len(p_values)
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (total - rank) * float(p_values[index])))
        adjusted[index] = running
    return adjusted


def block_metrics(block):
    parts = {c: g.set_index("source_record_id").sort_index() for c, g in block.groupby("condition")}
    base = parts["archived_json"]
    results = {}
    for c, g in parts.items():
        require(g.index.equals(base.index) and len(g) == 32 and g.old_gold.equals(base.gold), "unpaired request or old gold")
        if c in DIRECTIONS:
            continue
        require(g.gold.equals(base.gold), "representation changes gold")
        exp = "E2" if c.startswith("E2_") else "E1"
        for r in (("U", "M", "W") if exp == "E2" else ROUTES):
            results[exp, c, "auroc", r] = auc(g.gold, g[r])
    for r in ROUTES:
        results["E1", "card_minus_json", "auroc_difference", r] = (
            results["E1", "E1_card", "auroc", r] - results["E1", "archived_json", "auroc", r])
    results[E1] = results["E1", "card_minus_json", "auroc_difference", "U"] - results["E1", "card_minus_json", "auroc_difference", "F"]
    for r in ("W", "M", "U"):
        for layout in ("json", "card"):
            results["E2", layout + "_literal_minus_alias", "auroc_difference", r] = (
                results["E2", "E2_literal_" + layout, "auroc", r] - results["E2", "E2_alias_" + layout, "auroc", r])
        results["E2", "card_minus_json", "interaction_literal_minus_alias", r] = (
            results["E2", "card_literal_minus_alias", "auroc_difference", r] -
            results["E2", "json_literal_minus_alias", "auroc_difference", r])
        results["E2", "alias_json_minus_archived_json", "auroc_difference", r] = (
            results["E2", "E2_alias_json", "auroc", r] - results["E1", "archived_json", "auroc", r])
    for c, sign in DIRECTIONS.items():
        g = parts[c]
        require(set(g.edit_group) == {"T", *CONTROLS} and g.groupby("edit_group").size().eq(8).all()
                and g.gold.sub(base.gold).eq(sign * g.edit_group.eq("T").astype(int)).all(), "unexpected policy edit")
        for r in ROUTES:
            stale = auc(g.gold, base[r])
            updated = auc(g.gold, g[r])
            results["E3", c, "old_score_old_gold", r] = results["E1", "archived_json", "auroc", r]
            results["E3", c, "old_score_new_gold", r] = stale
            results["E3", c, "new_score_new_gold", r] = updated
            results["E3", c, "updated_minus_stale", r] = updated - stale
            drift = sign * (g[r] - base[r])
            for group in CONTROLS:
                selected = g.edit_group.isin(("T", group))
                results["E3", c, "L_" + group, r] = auc(g.loc[selected, "edit_group"].eq("T"), drift[selected])
        for group in CONTROLS:
            measure = "L_" + group
            results["E3", c, measure, "U-F"] = results["E3", c, measure, "U"] - results["E3", c, measure, "F"]
    return results


def block_draw_weights(blocks):
    rng = np.random.default_rng(SEED)
    strata = blocks.get_level_values("stratum_id")
    require(len(blocks) == 48 and strata.nunique() == 6 and strata.value_counts().eq(8).all(), "unexpected block population")
    weights = np.zeros((BOOTSTRAPS, len(blocks)), dtype=float)
    for stratum in sorted(set(strata)):
        positions = np.flatnonzero(strata == stratum)
        draws = rng.integers(0, len(positions), size=(BOOTSTRAPS, len(positions)))
        for offset, position in enumerate(positions):
            weights[:, position] = (draws == offset).sum(axis=1)
    return weights


def guard_primary(totals, simulated):
    # Block AUROCs at these three endpoints have dyadic denominators. The unscaled
    # sums preserve exact comparisons at ties in the discrete bootstrap distribution.
    comparisons = []
    for key in (E1, E2):
        distance = abs(totals[key])
        centered = abs(simulated[key] - totals[key])
        p = (np.count_nonzero(centered >= distance) + 1) / (BOOTSTRAPS + 1)
        comparisons.append(dict(experiment=key[0], test=key[2], components=1, raw_p=p))
    components = {}
    for c in DIRECTIONS:
        for group in CONTROLS:
            key = ("E3", c, "L_" + group, "U")
            components[key] = null_centered_p(simulated[key], estimate=totals[key], boundary=48 * 0.5, alternative="greater")
    comparisons.append(dict(experiment="E3", test="all_six_L_above_0.5", components=6, raw_p=max(components.values())))
    family = pd.DataFrame(comparisons).assign(model=MODELS[0])
    family["holm_p"] = _holm_adjust(family.raw_p.to_numpy())
    family["reject_at_0.05"] = family.holm_p <= 0.05
    return family, components


def summarize(matrix, weights, label):
    totals = matrix.sum()
    simulated = pd.DataFrame(weights @ matrix.to_numpy(), columns=matrix.columns)
    estimates = pd.DataFrame(dict(estimate=totals / len(matrix),
                                  ci_low=simulated.quantile(.025) / len(matrix),
                                  ci_high=simulated.quantile(.975) / len(matrix)))
    estimates["model"] = label
    estimates["blocks"] = len(matrix)
    return estimates, totals, simulated


def run():
    source = STUDY / "analysis_inputs" / TAG / "synthetic_records.parquet"
    records = pd.read_parquet(source)
    require(set(records.model) == set(MODELS), "wrong guard-model population")
    matrices = {}
    for model, rows in records.groupby("model"):
        entries = {k: block_metrics(g) for k, g in rows.groupby(["stratum_id", "superblock_id"])}
        matrix = pd.DataFrame.from_dict(entries, orient="index").sort_index().sort_index(axis=1)
        matrix.index = pd.MultiIndex.from_tuples(matrix.index, names=["stratum_id", "superblock_id"])
        matrix.columns = pd.MultiIndex.from_tuples(matrix.columns, names=METRIC)
        require(np.isfinite(matrix.to_numpy()).all(), "missing block estimate")
        matrices[model] = matrix
    sg, lg = (matrices[m] for m in MODELS)
    require(sg.index.equals(lg.index) and sg.columns.equals(lg.columns), "different paired designs")
    weights = block_draw_weights(sg.index)
    summaries = []
    all_matrices = {**matrices, "shieldgemma_minus_llama_guard_3": sg - lg}
    for label, matrix in all_matrices.items():
        effects, totals, simulated = summarize(matrix, weights, label)
        if label == MODELS[0]:
            family, components = guard_primary(totals, simulated)
            effects["component_p_one_sided"] = pd.Series(components)
        summaries.append(effects.reset_index())
    effects = pd.concat(summaries, ignore_index=True)
    block_rows = pd.concat(matrices, names=["model"]).stack(METRIC, future_stack=True).dropna().rename("value").reset_index()
    stale_path = STUDY / "design/e3_stale_by_block.csv"
    archived = pd.read_csv(stale_path).rename(columns={"block":"superblock_id", "stratum":"stratum_id"})
    keys = ["model", "stratum_id", "superblock_id", "condition", "route"]
    check = block_rows[block_rows.measure.isin(["old_score_old_gold", "old_score_new_gold"])].pivot(index=keys, columns="measure", values="value")
    ref = archived.set_index(keys).sort_index()
    require(check.index.equals(ref.index) and np.allclose(check[ref.columns], ref, rtol=0, atol=1.e-12),
            "static E3 comparator differs from the pre-inference archive")
    reference = STUDY / "synthetic_primary" / TAG
    compare_table(effects, reference / "effects.csv")
    compare_table(family, reference / "primary_tests.csv")
    compare_table(block_rows, reference / "block_metrics.parquet")


if __name__ == "__main__":
    run()
