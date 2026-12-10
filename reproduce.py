"""Verify the replication files, replay stored predictions, or regenerate the figures."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent


def verify_files():
    manifest = ROOT / "SHA256SUMS"
    entries = manifest.read_text(encoding="utf-8").splitlines()
    seen = set()
    for entry in entries:
        digest, name = entry.split("  ", 1)
        path = (ROOT / name).resolve()
        if path == ROOT or not path.is_relative_to(ROOT) or name in seen:
            raise ValueError(f"Invalid manifest entry: {name}")
        seen.add(name)
        if not path.is_file():
            raise FileNotFoundError(f"Missing replication file: {name}")
        with path.open("rb") as handle:
            actual = hashlib.file_digest(handle, "sha256").hexdigest()
        if actual != digest:
            raise ValueError(f"Checksum mismatch: {name}")
    print(f"Verified SHA-256 for {len(seen)} files.", flush=True)


def run(script, *options):
    env = os.environ.copy()
    env.pop("PYTHONOPTIMIZE", None)
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        env.setdefault(name, "1")
    print(f"Running {script}", flush=True)
    subprocess.run([sys.executable, "-B", str(ROOT / script), *map(str, options)],
                   cwd=ROOT, env=env, check=True)


def draw_figures(output):
    import pandas as pd

    output.mkdir(parents=True, exist_ok=True)
    for script in ("plot_results", "plot_policy_edit", "plot_evidence"):
        run(f"figures/{script}.py", "--output-dir", output)
    run("figures/revision_checks.py", "--output", output / "revision_checks.csv")
    for name in ("source_data", "policy_edit_data", "evidence_data", "revision_checks"):
        filename = name + ".csv"
        options = dict(float_precision="round_trip")
        if name == "evidence_data":
            options["dtype"] = {"category": str, "series": str}
        rebuilt = pd.read_csv(output / filename, **options)
        frozen = pd.read_csv(ROOT / "figures" / filename, **options)
        pd.testing.assert_frame_equal(rebuilt, frozen, check_exact=False, rtol=1e-11, atol=2e-12)
        print(f"Matched {len(frozen)} rows in {filename}.", flush=True)
    references = sorted((ROOT / "figures" / "reference").glob("*.pdf"))
    if len(references) != 14:
        raise ValueError("Expected fourteen reference plots")
    for reference in references:
        with (output / reference.name).open("rb") as handle:
            if handle.read(5) != b"%PDF-":
                raise ValueError(f"Invalid figure: {reference.name}")
    print(f"Rebuilt all {len(references)} data figures in {output}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("verify", "request", "renderer", "analysis", "figures", "diagrams", "all"),
                        nargs="?", default="all")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "output",
                        help="Parent directory for generated figures or slides")
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if args.task in ("all", "figures", "diagrams") and output == ROOT:
        parser.error("Choose an output directory separate from the distributed source folders")
    verify_files()
    if args.task in ("request", "all"):
        run("replay/replay_request.py")
    if args.task in ("analysis", "all"):
        for script in ("replay_sensitivities", "replay_paired", "replay_transfer"):
            run(f"replay/{script}.py")
    if args.task in ("renderer", "analysis", "all"):
        run("replay/replay_renderer_terms.py")
    if args.task in ("figures", "all"):
        draw_figures(output / "figures")
    if args.task == "diagrams":
        run("diagrams/build_text_figures.py", "--output-dir", output / "diagrams")


if __name__ == "__main__":
    main()
