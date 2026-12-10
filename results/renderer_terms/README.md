# Frozen field decoder across two request renderings

This CPU replay reproduces main Table 3 and the accompanying analysis in Supplement S1. Each of 1,536 synthetic requests has one reference verdict, five field scores and an archived decoder score in each of two renderings for both guard checkpoints. The pairing uses the original synthetic request ID, policy ID and stratum. Each policy has 16 restricted and 16 permitted requests.

From the top of the extracted supplementary archive or the repository, use a Python environment with NumPy, pandas, PyArrow and SciPy. The tested versions are in `requirements.txt`.

~~~shell
python -m pip install -r requirements.txt
python replay/replay_renderer_terms.py
~~~

In the full repository, `python reproduce.py renderer` also checks file integrity. Once dependencies are installed, the replay runs offline.

| File | Contents |
| --- | --- |
| field_scores.parquet | 6,144 rows. Keys are model, condition, stratum_id, superblock_id and source_record_id. The condition is archived_json or E1_card. Gold is 1 for restricted and 0 for permitted. Principal, operation, object, environment and constraint hold isolated-field scores. U is the corresponding archived decoder probability. |
| decoders.json | Each guard's frozen role and feature order, clipping bound, pilot mean and scale, coefficients and intercept. |
| reference.json | Reference results checked by the script. AUROCs are ordered as original JSON, role card, JSON product with card remainder, and card product with JSON remainder. |

The product is the fitted coefficient times the standardized principal and operation score logits. The remainder includes the intercept and all other decoder terms. The two mixed scores combine contributions from the same request in the two formats. For each guard, the script checks reconstructed probabilities and within-policy AUROCs against the archived scores.

Each restore contrast gives the change from the observed role-card AUROC and its lower and upper pointwise 95% limits from 10,000 stratified paired bootstrap draws of whole policies. The two mixed-policy counts refer to JSON and card, respectively. A policy counts if opposite verdicts share an identical five-score vector after clipping. The final line gives the number of policies free of such ties in both formats, followed by their mean within-policy AUROCs in JSON and card.
