# Figure index

All reference PDFs open directly. Data-figure PDFs were archived with the manuscript. Editable diagrams use one shape per text or drawing element in the PowerPoint deck.

| Figure | Reference PDF | Source |
| --- | --- | --- |
| 1 | [Study design and research questions](../diagrams/study_map.pdf) | [Editable deck, slide 1](../diagrams/framework_sketches.pptx) |
| 2 | [Four guardrail interfaces for one request](../diagrams/method.pdf) | [Editable deck, slide 2](../diagrams/framework_sketches.pptx) |
| 3 | [Grant and revocation targets and unchanged controls](../diagrams/edit_design.pdf) | [Editable deck, slide 3](../diagrams/framework_sketches.pptx) |
| 4 | [C1 ranking controls and permutation reference](reference/c1_controls.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| 5 | [Paired format and policy-expression effects](reference/effects.pdf) | [Data](source_data.csv) · [Python](plot_results.py) |
| 6 | [Decisions lost or gained after reformatting](reference/renderer_changes.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| 7 | [Performance after representation-specific adaptation](reference/adaptation.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| 8 | [Correct decisions at both endpoints of a policy edit](reference/edit_endpoints.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| 9 | [Edit contrasts and localization](reference/policy_edit.pdf) | [Data](policy_edit_data.csv) · [Python](plot_policy_edit.py) |
| 10 | [Construction of the native workflow cohorts](../diagrams/workflow_design.pdf) | [Editable deck, slide 4](../diagrams/framework_sketches.pptx) |
| 11 | [Distribution of results across OpenFGA workflows](reference/workflow_spread.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| 12 | [Restricted requests found under review quotas](reference/review_budget.pdf) | [Data](source_data.csv) · [Python](plot_results.py) |
| A.1 | [Transfer to new permission graphs and within-generator refits](reference/generator_transfer.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| B.1 | [Historical Lakekeeper verdicts and score movement](reference/native_history.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| C.1 | [Review yield at fixed input-token budgets](reference/token_budget.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| C.2 | [Token accounting under alternative reuse settings](reference/token_reuse.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| C.3 | [Review precision under alternative prevalences](reference/prevalence.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |
| C.4 | [Grouped HFR sensitivity results](reference/curated_bounds.pdf) | [Data](evidence_data.csv) · [Python](plot_evidence.py) |

The [secondary checks](revision_checks.csv) give workflow, leave-one-out and policy-edit statistics used to interpret the plots. The [corresponding script](revision_checks.py) regenerates them from the frozen data. Each plotted estimate with a source-path column points to a file inside this package.

From the repository root, `python reproduce.py figures` rebuilds all plots from the analytical tables, re-extracts the three plotting CSVs, and compares these and the secondary-check CSV with the distributed values. To redraw from the distributed CSVs alone, run these commands.

~~~shell
python figures/plot_results.py --from-csv
python figures/plot_policy_edit.py --from-csv
python figures/plot_evidence.py --from-csv
~~~

The default destination is `output/figures/`. The plotting scripts accept `--output-dir` and an optional `--proof-dir` for PNG and SVG previews. Rebuilt PDF bytes can vary with the font and graphics libraries. Numerical checks compare the plotting tables.

The manuscript data PDFs used Matplotlib 3.10.0 with FreeType 2.13.3. In a fresh Windows environment, the Matplotlib 3.10.0 wheel used FreeType 2.6.1. All fourteen rebuilt figures retained their page dimensions and extracted text. Small glyph-position differences were visible in a pixel comparison. The reference PDFs preserve the manuscript rendering.
