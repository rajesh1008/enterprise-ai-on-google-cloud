def validate(judge_name, notes, gold, seed):
    verdicts = [judge(judge_name, nt, rnd) for nt in notes]
    for c in CRITERIA:
        tp = ...; fn = ...; tn = ...; fp = ...
        res[c] = {"sensitivity": f"{tp}/{tp+fn}", "specificity": f"{tn}/{tn+fp}",
                  "sens_wilson": wilson(tp, tp + fn), "kappa": kappa(g, v)}
