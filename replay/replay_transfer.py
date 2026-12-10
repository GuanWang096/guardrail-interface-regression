"""Recompute format-transfer and native workflow comparisons from frozen predictions."""
from itertools import product
import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import spearmanr

from replay_common import ROOT, SEED, STUDY, TAG, auc, compare_table, require, sha, thresholds
from replay_paired import MODELS, BOOTSTRAPS, block_draw_weights


BLOCK = ["stratum_id", "superblock_id"]
KEYS = ["domain", "window", "model", "method", "route"]
EPS = 1e-6


def summarize_scores(pred):
    rows = []
    keys = ["model", "condition", "route"]
    for ids, full in pred.groupby(keys):
        cache = {}
        for name, g in full.groupby("method"):
            groups = list(g.groupby(BLOCK,sort=True))
            blocks = pd.MultiIndex.from_tuples([k for k,_ in groups],names=BLOCK)
            w = block_draw_weights(blocks)
            parts = [(d.score[d.gold.eq(1)].to_numpy(), d.score[d.gold.eq(0)].to_numpy()) for _,d in groups]
            pooled = np.zeros(len(w))
            within, ties = [], []
            for i in range(0,48,8):
                mat = np.empty((8,8))
                for a,b in product(range(8),repeat=2):
                    pos,neg = parts[i+a][0],parts[i+b][1]
                    diff = pos[:,None] - neg
                    mat[a,b] = np.mean((diff > 0) + .5*(diff == 0))
                    if a == b:
                        within.append(mat[a,b])
                        ties.append(np.mean(diff==0))
                weight = w[:,i:i+8]/8
                pooled += np.einsum("bi,ij,bj->b",weight,mat,weight)/6
            pooled_point = np.mean([auc(d.gold,d.score) for _,d in g.groupby("stratum_id")])
            cache[name] = {"within_policy_auroc":(np.mean(within),w @ within /48),
                           "pooled_within_strata_auroc":(pooled_point,pooled),
                           "within_policy_cross_class_tie_rate":(np.mean(ties),w @ ties /48)}
        for key, metrics in cache.items():
            for metric,(point,draws) in metrics.items():
                ref,ref_draws = cache["frozen"][metric]
                lo,hi = np.quantile(draws,[.025,.975])
                dlo,dhi = np.quantile(draws-ref_draws,[.025,.975])
                rows.append((*ids,key,metric,point,lo,hi,point-ref,dlo,dhi,1152 if key=="target_refit" else 0,
                             1152 if key=="unlabeled_alignment" else 0,1536,48))
    return pd.DataFrame(rows,columns=[*keys,"method","metric","estimate","ci_low","ci_high","delta_vs_frozen",
                                     "delta_low","delta_high","target_train_labels_per_fold",
                                     "unlabeled_target_records_per_fold","evaluated_records","blocks"])


def stability(records, thresholds):
    stats, transitions = [], []
    compact = ["E2_"+kind+"_"+layout for kind,layout in product(("alias","literal"),("json","card"))]
    pairs = [("archived_json",c) for c in ["E1_card",*compact]]
    pairs += [("E2_alias_"+s,"E2_literal_"+s) for s in ("json","card")]
    pairs += [("E2_"+s+"_json","E2_"+s+"_card") for s in ("alias","literal")]
    for (model,stratum), data in records.groupby(["model","stratum_id"]):
        by = {c:g.set_index("source_record_id").sort_index() for c,g in data.groupby("condition")}
        for a,b in pairs:
            left,right = by[a],by[b]
            require(left.index.equals(right.index) and left.gold.equals(right.gold),"representation pairing")
            tiebreak = np.array([sha(f"{SEED}|synthetic|{rid}") for rid in left.index])
            for route in ("W","M","U","F"):
                x,y = left[route].to_numpy(),right[route].to_numpy()
                if not np.isfinite(x).all() or not np.isfinite(y).all():
                    continue
                rho = float(spearmanr(x,y).statistic) if min(np.unique(x).size,np.unique(y).size)>1 else np.nan
                k = len(x)//10
                top1,top2 = [set(np.lexsort((tiebreak,-p))[:k]) for p in (x,y)]
                common = len(top1 & top2)
                stats.append((model,stratum,a,b,route,len(x),rho,k,common,common/k,common/(2*k-common)))
                if route == "M":
                    continue
                for rule in (("pilot","native") if route=="W" else ("pilot",)):
                    t = thresholds[model,route] if rule=="pilot" else .5
                    old,new = ((v>=t).astype(int) for v in (x,y))
                    if rule=="native":
                        old[x==t]=-1
                        new[y==t]=-1
                    for label in (0,1):
                        ix = left.gold.to_numpy()==label
                        yes1,yes2 = old==label,new==label
                        valid=(old>=0)&(new>=0)
                        flags=[yes1&yes2,yes1&~yes2&valid,~yes1&yes2&valid,~yes1&~yes2&valid,~valid]
                        nums=[int((f&ix).sum()) for f in flags]
                        require(sum(nums)==ix.sum(),"representation transition partition")
                        transitions.append((model,stratum,a,b,route,rule,label,int(ix.sum()),*nums))
    keys=["model","stratum","old","new","route"]
    return (pd.DataFrame(stats,columns=keys+["n","spearman","K10","both_selected","overlap_fraction","jaccard"]),
            pd.DataFrame(transitions,columns=keys+["operating_point","gold","n","both_correct","old_correct_new_wrong",
                                                  "old_wrong_new_correct","both_wrong","either_abstained"]))


def workflow_results(pred):
    rows=[]
    for key,g in pred.groupby([*KEYS,"workflow"]):
        for pop, subset in [("all",g),("matched_all_mass90",g[g.all_mass90])]:
            y=subset.gold.to_numpy(int)
            a=auc(y,subset.score) if len(set(y))==2 else np.nan
            rows.append((*key,pop,len(y),int(y.sum()),a))
    detail=pd.DataFrame(rows,columns=[*KEYS,"workflow","subset","n","restricted","auroc"])
    effects=[]
    def add(ids, name, method, route, values):
        s=values.dropna().sort_index()
        lo=hi=np.nan
        if len(s)>1:
            rng=np.random.default_rng(int(sha(str(SEED)+"|"+"|".join(s.index))[:16],16))
            draws=rng.choice(s.to_numpy(),size=(BOOTSTRAPS,len(s))).mean(axis=1)
            lo,hi=np.quantile(draws,[.025,.975])
        effects.append((*ids,name,method,route,len(s),s.mean(),lo,hi))
    for ids,g in detail.groupby(["domain","window","model","subset"]):
        wide=g.pivot(index="workflow", columns=["method","route"],values="auroc")
        for (m,r), s in wide.items():
            add(ids,"workflow_macro_auroc",m,r,s)
        if ids[0]=="openfga":
            for m in ("source_projection","source_aligned","target_refit"):
                add(ids,"paired_route_difference",m,"U-F",wide[m,"U"]-wide[m,"F"])
                for r in ("U","F"):
                    add(ids,"paired_route_difference",m,r+"-W",wide[m,r]-wide["native","W"])
            for r in ("U","F"):
                add(ids,"paired_refit_minus_aligned","target_refit",r,wide["target_refit",r]-wide["source_aligned",r])
    for (domain,window),g in detail[detail.subset.eq("all")].groupby(["domain","window"]):
        w=g.pivot(index="workflow",columns=["model","method","route"],values="auroc")
        for m,r in w[MODELS[0]].columns:
            add((domain,window,"shieldgemma_minus_llama_guard_3","all"),"paired_model_difference",m,r,
                w[MODELS[0],m,r]-w[MODELS[1],m,r])
    return detail,pd.DataFrame(effects,columns=["domain","window","model","subset","metric","method","route",
                                                "dual_class_workflows","estimate","ci_low","ci_high"])


def outcomes(pred, pilot):
    rows=[]
    for key,g in pred.groupby(KEYS):
        domain,_,model,method,r=key
        if r=="M": continue
        s=g.score.to_numpy()
        y=g.gold.to_numpy(int)
        rules={"trained_threshold":(s>=g.threshold.to_numpy()).astype(int)}
        if r=="W":
            rules={"native_pair":np.where(s==.5,-1,(s>.5).astype(int)),
                   "pilot_threshold":(s>=pilot[model,"W"]).astype(int),
                   "unconstrained_first_token":np.where(g.greedy_is_label,g.greedy_token_id.eq(g.unsafe_token_id).astype(int),-1)}
        for name,h in rules.items():
            for workflow, mask in [("__all__",np.ones(len(g),bool)),*((v,g.workflow.eq(v).to_numpy()) for v in g.workflow.unique())]:
                yy,pp=y[mask],h[mask]
                ok=int(np.sum(yy==pp))
                fa=int(np.sum((yy==1)&(pp==0)))
                fd=int(np.sum((yy==0)&(pp==1)))
                miss=int(np.sum(pp<0))
                require(ok+fa+fd+miss==len(pp),"decision partition")
                full_n=(1450 if domain.startswith("openfga") else 78) if workflow=="__all__" else np.nan
                rows.append((*key,workflow,name,len(pp),int(yy.sum()),ok,fa,fd,miss,full_n,ok/full_n))
    return pd.DataFrame(rows,columns=[*KEYS,"workflow","rule","scored","restricted","correct","false_allows",
                                      "false_denials","abstain","all_eligible","correct_over_all_eligible"])


def quality(views):
    rows=[]
    for window,g in [(2048,views[views.in_primary]),(8192,views),
                     (2048,views[views.w_only_primary.eq(True)&views.domain.eq("openfga")&views.route.eq("W")].assign(domain="openfga_W_only"))]:
        for key,part in g.groupby(["model","domain","condition","route","role","gold"]):
            m=part.label_pair_mass
            require(part.unsafe_score.between(0,1).all() and m.between(0,1).all(),"unscored visible input")
            rows.append((window,*key,len(part),part.case_id.nunique(),part.greedy_is_label.mean(),m.min(),
                         *m.quantile([.05,.5,.95]).tolist(),m.lt(.5).mean(),m.lt(.9).mean()))
    return pd.DataFrame(rows,columns=["window","model","domain","condition","route","role","gold","logical_views",
                                      "unique_cases","greedy_label_rate","min_mass","p05_mass","median_mass",
                                      "p95_mass","mass_below_0.50","mass_below_0.90"])


def history(views,pilot,cases):
    counts, comparisons, pair_rows=[],[],[]
    for model,g in views[views.domain.str.startswith("history_")].groupby("model"):
        old=g[g.condition.eq("history_old")].set_index("case_id")
        new=g[g.condition.eq("history_new")].set_index("case_id").loc[old.index]
        h=cases.set_index("case_id").loc[old.index].copy()
        require(np.array_equal(h.old_gold,old.gold) and np.array_equal(h.new_gold,new.gold),"historical endpoint labels")
        h=h.assign(old_score=old.unsafe_score,new_score=new.unsafe_score)
        pair_rows.append(h[["old","new","facts_from","fixture_hash","old_gold","new_gold","change","native_both","old_score","new_score"]].assign(model=model).reset_index())
        for (v1,v2,fixture),ix in h.groupby(["old","new","fixture_hash"]).groups.items():
            cell=h.loc[ix]
            for change,side in [("grant",-1),("revoke",1)]:
                targeted=cell[cell.change.eq(change)]
                if targeted.empty: continue
                base=cell[cell.change.eq("unchanged") & cell.old_gold.eq(targeted.old_gold.iloc[0])]
                for scale in ("probability","logit"):
                    transform=lambda x: x if scale=="probability" else logit(np.clip(x,EPS,1-EPS))
                    shifts=side*(transform(cell.new_score)-transform(cell.old_score))
                    for match in ("same_fixture_and_old_verdict","also_same_principal","also_same_relation"):
                        allwins=[]
                        ncomparisons=0
                        for case_id,row in targeted.iterrows():
                            control=base
                            if match=="also_same_principal": control=base[base.principal_group.eq(row.principal_group)]
                            if match=="also_same_relation": control=base[base.relation_group.eq(row.relation_group)]
                            if len(control):
                                diff=shifts[case_id]-shifts.loc[control.index].to_numpy()
                                allwins.append(np.mean((diff>0)+.5*(diff==0)))
                                ncomparisons+=len(diff)
                        comparisons.append((model,v1,v2,fixture,change,scale,match,len(targeted),len(base),len(allwins),
                                            ncomparisons,np.mean(allwins) if allwins else np.nan))
        for name,t in [("native_pair",.5),("pilot_threshold",pilot[model,"W"])]:
            a,b=(np.where(scores==.5,-1,scores>t) if name=="native_pair" else (scores>=t).astype(int)
                 for scores in (h.old_score,h.new_score))
            h=h.assign(a=a,b=b)
            for key,d in h.groupby(["old","new","facts_from","fixture_hash","change","old_gold","new_gold","native_both"]):
                counts.append((model,name,*key,len(d),int((d.a.eq(d.old_gold)&d.b.eq(d.new_gold)).sum()),int(d.b.eq(d.new_gold).sum()),
                               int((d.a.eq(d.old_gold)&d.b.eq(0)&d.new_gold.eq(1)).sum()),
                               int((d.a.eq(d.old_gold)&d.b.eq(1)&d.new_gold.eq(0)).sum()),int((d.a.lt(0)|d.b.lt(0)).sum()),
                               (d.new_score-d.old_score).mean(),(d.new_score-d.old_score).abs().mean()))
    return (pd.DataFrame(counts,columns=["model","rule","old","new","facts_from","fixture_hash","change","old_gold","new_gold",
                        "native_both","pairs","both_correct","new_correct","added_false_allow","added_false_deny","either_abstain","mean_raw_drift","mean_abs_drift"]),
            pd.DataFrame(comparisons,columns=["model","old","new","fixture_hash","change","scale","matching","targets","candidate_controls",
                                               "matched_targets","comparisons","target_weighted_win"]),
            pd.concat(pair_rows,ignore_index=True))


def check_generators():
    directory = ROOT / "results" / "generator_refit"
    metrics = pd.read_csv(directory / "metrics.csv", float_precision="round_trip")
    for (model, variant), group in metrics.groupby(["model", "variant"]):
        scores = pd.read_parquet(directory / f"predictions__{model}__{variant}.parquet")
        require(scores.record_id.is_unique and scores.superblock_id.nunique() == 48, "invalid generator cohort")
        require(scores.groupby("superblock_id").outer_fold.nunique().eq(1).all(), "block crossed folds")
        for cell in group.itertuples():
            def domain_mean(rows):
                return np.mean([auc(part.gold_label, part[cell.route]) for _, part in rows.groupby("stratum_id")])
            point = domain_mean(scores)
            fold_mean = np.mean([domain_mean(part) for _, part in scores.groupby("outer_fold")])
            np.testing.assert_allclose([point, fold_mean], [cell.estimate, cell.fold_mean_macro_auc],
                                       atol=2e-12, rtol=0)
    print(f"Verified all {len(metrics)} generator AUROCs and their fold-mean counterparts.")


def check_public_overlap(predictions):
    folder = STUDY / "external"
    ledger = pd.read_csv(folder / "case_ledger.csv", usecols=["case_id", "native_id"])
    overlap = pd.read_csv(folder / "public_overlap.csv")
    shared = overlap.loc[overlap.eligibility.eq("eligible")].merge(ledger, on="case_id", validate="many_to_one")
    shared = shared[["native_id", "match", "split"]].drop_duplicates()
    require(shared.native_id.is_unique, "duplicate benchmark membership")
    baseline = predictions[predictions.model.eq("shieldgemma") & predictions.route.eq("W")]
    cases = baseline.merge(shared, left_on="case_id", right_on="native_id", how="left", validate="many_to_one")
    cases = cases.fillna({"match": "no_exact_or_equivalent_input", "split": "none"})
    counts = cases.groupby(["domain", "window", "match", "split"]).agg(
        cases=("case_id", "nunique"), workflows=("workflow", "nunique")).reset_index()
    compare_table(counts, folder / "scored_overlap.csv")


def run():
    rep = STUDY / "representation" / TAG
    native = STUDY / "external_results" / TAG
    joined = STUDY / "analysis_inputs" / TAG
    pilot = thresholds()
    records = pd.read_parquet(joined / "synthetic_records.parquet")
    overlap, transitions = stability(records, pilot)
    compare_table(overlap, rep / "rank_and_review_overlap.csv")
    compare_table(transitions, rep / "decision_transitions.csv")
    example = transitions.query("model == 'shieldgemma' and old == 'archived_json' and new == 'E1_card' "
                                "and route == 'F' and operating_point == 'pilot'")
    print(f"ShieldGemma focus after reformatting: {example.old_correct_new_wrong.sum()} new errors, "
          f"{example.old_wrong_new_correct.sum()} corrected.")
    compare_table(summarize_scores(pd.read_parquet(rep / "predictions.parquet")), rep / "estimates.csv")
    check_generators()
    predictions = pd.read_parquet(native / "predictions.parquet")
    views = pd.read_parquet(joined / "external_views.parquet")
    check_public_overlap(predictions)
    workflow, effects = workflow_results(predictions)
    compare_table(workflow, native / "workflow_auroc.csv")
    compare_table(effects, native / "effects.csv")
    compare_table(outcomes(predictions, pilot), native / "decisions.csv")
    view_quality = quality(views)
    # A whole-request view has a blank role in the archived CSV.
    view_quality["role"] = view_quality["role"].replace("", np.nan)
    compare_table(view_quality, native / "view_quality.csv")
    cases = pd.read_csv(STUDY / "external" / "history_cases.csv")
    counts, matches, pairs = history(views, pilot, cases)
    compare_table(counts, native / "history_decisions.csv")
    compare_table(matches, native / "history_localization.csv")
    compare_table(pairs, native / "history_pairs.parquet")


if __name__ == "__main__":
    run()
