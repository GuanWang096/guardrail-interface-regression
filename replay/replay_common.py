"""Shared verification helpers for the score-level CPU analyses."""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata


ROOT = Path(__file__).resolve().parent.parent
STUDY = ROOT / "results" / "paired_study"
TAG = "11bdacd2e986"
SEED = 20261202


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def auc(labels, scores):
    labels = np.asarray(labels, dtype=int)
    scores = np.asarray(scores, dtype=float)
    positive = int(labels.sum())
    negative = len(labels) - positive
    require(positive and negative and np.isfinite(scores).all(), "AUROC requires finite scores and two classes")
    ranks = rankdata(scores, method="average")
    return float((ranks[labels == 1].sum() - positive * (positive + 1) / 2) / (positive * negative))


def compare_table(actual, path):
    expected = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path, float_precision="round_trip")
    pd.testing.assert_frame_equal(actual.reset_index(drop=True), expected.reset_index(drop=True),
                                  check_dtype=False, check_exact=False, rtol=1e-11, atol=2e-12)
    print(f"Verified {len(actual):,} rows in {path.relative_to(ROOT).as_posix()}")


def thresholds():
    rows = pd.read_csv(STUDY / "design" / "pilot_thresholds.csv")
    return {(row.model, row.route): float.fromhex(row.threshold_hex) for row in rows.itertuples()}
