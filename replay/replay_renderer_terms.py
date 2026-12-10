"""Replay the exploratory field-decoder comparison in main Table 3 and Supplement S1."""
import json
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.special import expit

from replay_common import ROOT, auc, require


DATA = ROOT / "results" / "renderer_terms"
FORMATS = ("archived_json", "E1_card")
PAIRS = ("json", "card", "json_product_card_rest", "card_product_json_rest")
KEY = ["stratum_id", "superblock_id", "source_record_id"]


def decoder_terms(frame, params):
    roles = params["semantic_roles"]
    epsilon = params["score_clip_epsilon"]
    clipped = frame[roles].clip(epsilon, 1.0 - epsilon)
    raw = clipped.to_numpy()
    logits = np.log(raw / (1.0 - raw))
    z = (logits - params["standardization_mean"]) / params["standardization_scale"]
    pairs = list(combinations(range(len(roles)), 2))
    names = roles + [f"{roles[i]}*{roles[j]}" for i, j in pairs]
    require(names == params["feature_names"], "Feature order differs from the frozen decoder")
    features = np.column_stack([z, *[z[:, i] * z[:, j] for i, j in pairs]])
    weights = np.asarray(params["coefficients"])
    product_index = names.index("principal*operation")
    keep = np.arange(len(names)) != product_index
    product = features[:, product_index] * weights[product_index]
    remainder = features[:, keep] @ weights[keep] + params["intercept"]
    error = np.max(np.abs(expit(product + remainder) - frame["U"].to_numpy()))
    require(error < 1e-12, "Reconstructed probabilities differ from the archived decoder scores")
    return clipped.assign(product=product, remainder=remainder, U=frame["U"], gold=frame["gold"]), error


def block_results(frame, params):
    fields, error = decoder_terms(frame, params)
    old, card = [fields.xs(fmt, level="condition").sort_index() for fmt in FORMATS]
    pd.testing.assert_series_equal(old.gold, card.gold)
    joined = old[["gold", "U"]].rename(columns={"U": "json"}).copy()
    joined["card"] = card.U
    joined[PAIRS[2]] = expit(old["product"] + card["remainder"])
    joined[PAIRS[3]] = expit(card["product"] + old["remainder"])
    for name, values in zip(PAIRS[:2], (old, card)):
        joined[f"{name}_rebuilt"] = expit(values["product"] + values["remainder"])
        # Test exact equality at archived precision after the decoder's clipping.
        group = values.reset_index().groupby(["stratum_id", "superblock_id", *params["semantic_roles"]])
        mixed = group["gold"].nunique().gt(1).groupby(level=[0, 1]).any()
        joined[f"{name}_mixed"] = mixed.reindex(joined.index.droplevel("source_record_id")).to_numpy()
    rows = []
    for (stratum, block), cases in joined.groupby(level=["stratum_id", "superblock_id"], sort=True):
        require(len(cases) == 32 and cases.gold.sum() == 16, "Expected 16 requests per verdict")
        scores = {name: auc(cases.gold, cases[name]) for name in PAIRS}
        for name in PAIRS[:2]:
            require(scores[name] == auc(cases.gold, cases[f"{name}_rebuilt"]), "Within-policy AUROC changed")
        rows.append(dict(stratum=stratum, block=block, **scores,
                         json_mixed=cases.json_mixed.iloc[0], card_mixed=cases.card_mixed.iloc[0]))
    return pd.DataFrame(rows), error


def paired_contrasts(blocks):
    counts = blocks.groupby("stratum").size().tolist()
    require(counts == [8] * 6, "Expected eight independent policies in each of six strata")
    scores = blocks.sort_values(["stratum", "block"])[list(PAIRS)].to_numpy().reshape(6, 8, 4)
    draws = np.random.default_rng(20261211).integers(0, 8, size=(10_000, 6, 8))
    boot = scores[np.arange(6)[None, :, None], draws].mean(axis=(1, 2))
    result = {}
    for index, name in ((2, "restore_product"), (3, "restore_remainder")):
        diff = scores[:, :, index] - scores[:, :, 1]
        low, high = np.quantile(boot[:, index] - boot[:, 1], [0.025, 0.975])
        result[name] = [diff.mean(), low, high]
    return result


def main():
    data = pd.read_parquet(DATA / "field_scores.parquet")
    decoders = json.loads((DATA / "decoders.json").read_text(encoding="utf-8"))
    reference = json.loads((DATA / "reference.json").read_text(encoding="utf-8"))
    groups = data.groupby(["model", "condition"], sort=True)
    require(set(groups.groups) == {(model, fmt) for model in decoders for fmt in FORMATS},
            "Unexpected checkpoint or format")
    require(groups.size().eq(1536).all(), "Expected 1,536 rows for each checkpoint and format")
    common = data.groupby(KEY).gold.agg(["nunique", "size"])
    require(len(common) == 1536 and common["nunique"].eq(1).all() and common["size"].eq(4).all(),
            "Request IDs or verdicts differ")
    for model, params in decoders.items():
        frame = data[data.model == model].set_index(["condition", *KEY], verify_integrity=True)
        blocks, error = block_results(frame, params)
        no_mixed = blocks[~(blocks.json_mixed | blocks.card_mixed)]
        result = {
            "auroc": blocks[list(PAIRS)].mean().to_list(),
            **paired_contrasts(blocks),
            "mixed_policies": [blocks.json_mixed.sum(), blocks.card_mixed.sum()],
            "no_mixed_policies": [len(no_mixed), no_mixed.json.mean(), no_mixed.card.mean()],
        }
        print(f"{model} (maximum reconstruction error {error:.3g})")
        for key, values in result.items():
            np.testing.assert_allclose(values, reference[model][key], rtol=0, atol=1e-12, err_msg=key)
            print(f"  {key}: " + ", ".join(f"{value:.6f}" for value in values))


if __name__ == "__main__":
    main()
