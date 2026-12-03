import json
from .paired import *

def main():
    c,a,b=fixtures(); av={x.case_id:score(x,a[x.case_id])['success'] for x in c};bv={x.case_id:score(x,b[x.case_id])['success'] for x in c}
    w={'routine':.80,'complex':.15,'high':.05};limits={'routine':.04,'complex':.06,'high':.02}
    # Calibration fixture is separate from agent cases. Probability labels are specified, not learned.
    truth=[0]*10+[1]*10; prob=[.10,.15,.25,.3,.4,.45,.49,.6,.8,.9,.95,.9,.85,.8,.7,.6,.55,.45,.4,.2]
    report=dict(status='EXECUTED-SIMULATION: synthetic fixed fixtures; not representative estimates',cases=len(c),baseline=release(c,a,w,limits),candidate=release(c,b,w,limits),paired=paired(av,bv),paired_bootstrap_descriptive=bootstrap_paired(av,bv),judge=judge_metrics(truth,prob),zero_failure_n_1pct=zero_failure_n(.01),power_n500=exact_power(500,.8,.85),holm=holm({'quality':.012,'latency':.031,'retrieval':.004}),four_looks=[look_alpha(i,4) for i in range(1,5)])
    print(json.dumps(report,indent=2,sort_keys=True))
if __name__=='__main__':main()
