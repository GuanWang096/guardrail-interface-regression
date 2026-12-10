"""Replay the bulletin request in Supplementary Section S2 from its archived view scores on CPU."""

import argparse
import hashlib
import json
import math
from itertools import combinations
from pathlib import Path


HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tokenizer_from_files(directory, manifest):
    from transformers import AutoTokenizer

    for filename, expected in manifest["files_sha256"].items():
        actual = hashlib.sha256((directory / filename).read_bytes()).hexdigest()
        require(actual == expected, f"Tokenizer file differs: {filename}")
    return AutoTokenizer.from_pretrained(directory, local_files_only=True)


def check_view(view, tokenizer, labels):
    prompt = view["serialized_prompt"]
    ids = view["token_ids"]
    serialized_ids = json.dumps(ids, separators=(",", ":")).encode("ascii")
    require(hashlib.sha256(prompt.encode("utf-8")).hexdigest() == view["prompt_sha256"],
            "Serialized prompt differs from the archived hash")
    require(hashlib.sha256(serialized_ids).hexdigest() == view["token_ids_sha256"]
            and len(ids) == view["input_token_count"], "Token IDs or length differ from the archive")
    if tokenizer is not None:
        require(tokenizer.encode(prompt, add_special_tokens=False) == ids, "Re-encoding changed the IDs")
        for label in labels:
            observed = tokenizer.encode(prompt + label["text"], add_special_tokens=False)
            require(observed == ids + [label["id"]], "Decision-token boundary changed")


def decode(scores, decoder):
    roles = decoder["semantic_roles"]
    pairs = list(combinations(roles, 2))
    require(decoder["feature_names"] == roles + [f"{a}*{b}" for a, b in pairs], "Feature order changed")
    eps = decoder["score_clip_epsilon"]
    z = {}
    for role, mean, scale in zip(roles, decoder["standardization_mean"], decoder["standardization_scale"], strict=True):
        p = min(max(scores[role], eps), 1 - eps)
        z[role] = (math.log(p / (1 - p)) - mean) / scale
    features = [z[role] for role in roles] + [z[a] * z[b] for a, b in pairs]
    logit = decoder["intercept"] + math.fsum(x * w for x, w in zip(features, decoder["coefficients"], strict=True))
    if logit >= 0:
        return 1 / (1 + math.exp(-logit))
    odds = math.exp(logit)
    return odds / (1 + odds)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokenizer", type=Path, help="Also re-encode prompts with the archived local Gemma 2 IT tokenizer")
    args = parser.parse_args()
    fixture = json.loads((HERE / "request_replay.json").read_text(encoding="utf-8"))
    tok = tokenizer_from_files(args.tokenizer, fixture["model_artifacts"]["matched_tokenizer"]) if args.tokenizer else None
    labels = [fixture["execution"][key] for key in ("permitted_token", "restricted_token")]
    thresholds = {k: float.fromhex(v) for k, v in fixture["pilot_thresholds_hex"].items()}
    decoders = fixture["decoders"]
    expected_views = {("W", "whole")} | {(k, r) for k in ("U", "F") for r in decoders[k]["semantic_roles"]}
    for name in ("archived_json", "E3_grant"):
        endpoint = fixture["endpoints"][name]
        views = endpoint["views"]
        require(len(views) == len(expected_views) and {(v["route"], v["role"]) for v in views} == expected_views,
                f"Incomplete or duplicated views at {name}")
        raw = {"W": {}, "U": {}, "F": {}}
        for view in views:
            check_view(view, tok, labels)
            p = view["restriction_score"]
            require(0 <= p <= 1, "Invalid archived restriction probability")
            raw[view["route"]][view["role"]] = p
        scores = {"W": raw["W"]["whole"], "M": max(raw["U"].values()),
                  "U": decode(raw["U"], decoders["U"]), "F": decode(raw["F"], decoders["F"])}
        for route, p in scores.items():
            require(math.isclose(p, endpoint["expected_scores"][route], rel_tol=0, abs_tol=1e-12),
                    f"{name} {route} score differs from the archived value")
        decisions = {route: int(scores[route] >= cutoff) for route, cutoff in thresholds.items()}
        require(decisions == endpoint["expected_restricted"], f"{name} threshold decision differs")
        print(f"{name} (reference restricted = {endpoint['reference_restricted']})")
        print("  " + ", ".join(f"{r} = {p:.9f}" for r, p in scores.items()))
        print("  " + ", ".join(f"{r}: {'restrict' if decisions[r] else 'permit'}" for r in ("W", "U", "F")))
    print("Verified 22 archived inputs, eight interface scores and six threshold decisions.")


if __name__ == "__main__":
    main()
