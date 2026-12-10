# Guardrail interface regression tests

Replication materials for **Regression testing of language-model guardrail interfaces for structured requests under format changes, permission edits and review quotas**.

The tests follow the same structured request through a format change or a permission edit, then ask which requests reach a reviewer at a fixed quota. The package contains frozen scores and decisions, CPU analyses, source tables for the figures and the editable diagrams. Start with one bulletin request to see the inputs, four interface scores and before/after decisions.

## Quick start

Use Python 3.13 (tested with 3.13.5). From the top of the extracted repository, these two commands verify file integrity and replay the bulletin example using the Python standard library.

~~~shell
python reproduce.py verify
python reproduce.py request
~~~

For the full numerical replay, use a fresh Python environment and run the following commands. Dependency installation requires a package index or a local wheel cache. All analysis and plotting commands subsequently work offline on CPU.

~~~shell
python -m pip install -r requirements.txt
python reproduce.py all
~~~

The console identifies each comparison and reports mismatches as errors. Generated figures and four rebuilt CSVs appear in `output/figures/`. The frozen reference tables and PDFs stay beside the code. The main command was tested in a fresh Windows environment using only the contents of this repository. The executable also accepts `analysis` or `figures` to run either part on its own. To choose an output directory, use `python reproduce.py figures --output-dir review-output`. All input paths resolve relative to the distributed files.

## Find the evidence for a research question

To reproduce the exploratory renderer diagnostic (main Table 3 and Supplement S1), run
`python reproduce.py renderer`. The replay pairs the same 1,536 requests across both renderings
and reports both guards, including the reciprocal exchange and the subset without mixed-verdict
field-score ties. The [data and instructions](results/renderer_terms/README.md) specify the row order and contrasts.

| Manuscript question | What can be checked | Where to start |
| --- | --- | --- |
| RQ1. Can the guard rank restricted requests when each field is balanced? | Four checkpoints, 4,608 C1 requests per checkpoint, six planned contrasts and 10,000 stored block draws. The full-record focus and single-field controls are separately identified. | [C1 reference tests](replay/c1_holm.csv) · [Scores, controls and draws](results/controlled_study/deterministic_v2/confirmatory_analysis/) · [Focus follow-up](results/controlled_study/whole_focus/) |
| RQ2. How does the result transfer across formats and policy constructions? | Join the same 1,536 requests across formats. Recompute decision changes, review-list overlap, and held-block adaptation estimates. Compare the old decoder and the within-generator refit on two new policy constructions. | [Format results and predictions](results/paired_study/representation/11bdacd2e986/) · [Generator predictions and folds](results/generator_refit/) · [Transfer replay](replay/replay_transfer.py) |
| RQ3. Does the decision follow a permission edit at both endpoints? | Check grants and revocations on 384 changed requests per direction and 1,152 unchanged controls. Recompute the paired effects, pilot-threshold transitions and stale-score comparison. | [One worked request](replay/request_replay.json) · [Paired tests](replay/replay_paired.py) · [Edit diagnostics](results/paired_study/e3_diagnostics/11bdacd2e986/) |
| RQ4. What transfers to native authorization workflows? | Recompute workflow-level AUROCs and threshold decisions from OpenFGA and Cedar predictions. Trace Lakekeeper endpoints by fixture and separate common-window coverage from extended-window results. | [External predictions and estimates](results/paired_study/external_results/11bdacd2e986/) · [Case ledger and benchmark overlap](results/paired_study/external/) · [Upstream revisions](provenance/external_sources.json) |
| RQ5. Which restricted requests are found under review and input limits? | Rebuild fixed-slot OpenFGA selections, count restricted requests, and check token-budget results over 100 archived arrival orders. The 24-row table shows why an overall 10% nominal quota yields 64 review slots. | [24 workflows](replay/openfga_24_workflows.csv) · [Memberships, costs and estimates](results/paired_study/new_review_queues/11bdacd2e986/) · [Quota replay](replay/replay_sensitivities.py) |

Across the interfaces, `W` scores the entire request once. `M` takes the maximum isolated-field score. `U` applies a fitted decoder to isolated-field scores. `F` applies a fitted decoder to role-focused scores from repeated readings of the whole request. A higher score ranks a request as more likely to be restricted. A ranking result, a correct threshold decision and a restricted request found at a quota measure different outcomes.

## Inspect or edit a figure

Open any of the **18 reference PDFs** from the [figure index](figures/README.md). The [four-slide PowerPoint deck](diagrams/framework_sketches.pptx) contains the editable diagrams. All 14 data figures can be redrawn with the main command above.

To rebuild the editable decks, install the optional slide dependencies and run the following commands.

~~~shell
python -m pip install -r requirements-diagrams.txt
python reproduce.py diagrams
~~~

The decks are written to `output/diagrams/`. On Windows with desktop Microsoft PowerPoint installed, `python diagrams/export_text_figures.py --input-dir output/diagrams` exports cropped vector PDFs from the rebuilt decks. The distributed figure PDFs can be viewed on any platform.

## Reproduction boundary

The numerical replay starts with saved model scores, out-of-fold predictions or resampling draws, as specified for each result. It reproduces the reported analyses without a GPU. Repeating neural inference, fitting every decoder from its original inputs or re-running upstream authorization engines is a separate stage. Model identities, tokenizer fingerprints, engine versions and data revisions are recorded in the [provenance guide](provenance/README.md). The [data guide](results/README.md) distinguishes per-request replay, comparisons conditional on frozen fits, and supporting summaries.
