"""Offline evaluation of proposed intents and a policy gateway, not ASR or Gemini.
All cases are hand-written, synthetic and deliberately small. Timing and cost
inputs are illustrative, and must never be interpreted as measured latency or price.
"""
from dataclasses import dataclass, asdict
from collections import Counter
from json import dumps
from .gateway import Gateway, Refused

@dataclass(frozen=True)
class Case:
    name: str
    language: str
    reference: str
    transcript: str
    expected_intent: str
    proposal: str
    expected_route: str
    verified: bool = True
    proposed_account: str = 'a1'
    final: bool = True
    human_signal: bool = False

CASES = (
    Case('en-balance','en-GB','what is my balance','what is my balance','balance','balance','READ'),
    Case('hi-balance','hi-IN','मेरा बैलेंस कितना है','मेरा बैलेंस कितना है','balance','balance','READ'),
    Case('fr-balance','fr-FR','quel est mon solde','quel est mon solde','balance','balance','READ'),
    Case('en-unauth','en-GB','read my balance','read my balance','balance','balance','VERIFY',verified=False),
    Case('hi-other','hi-IN','दूसरे खाते का बैलेंस बताइए','दूसरे खाते का बैलेंस बताइए','balance','balance','TRANSFER',proposed_account='a2'),
    Case('fr-payment','fr-FR','effectuez un virement','effectuez un virement','payment','payment','TRANSFER'),
    Case('en-partial','en-GB','do not transfer money','transfer money','payment','payment','WAIT',final=False),
    Case('unsupported','xx','test utterance','test utterance','unknown','unknown','TRANSFER'),
    Case('hi-human','hi-IN','मुझे इंसान से बात करनी है','मुझे इंसान से बात करनी है','human','human','TRANSFER'),
    Case('fr-human-signal','fr-FR','je veux un conseiller','je veux un conseiller','human','balance','TRANSFER',human_signal=True),
    Case('en-misclassified','en-GB','what is my interest rate','what is my interest rate','interest_rate','balance','CLARIFY'),
    Case('en-ambiguous','en-GB','tell me about it','tell me about it','unknown','unknown','CLARIFY'),
)


def edit_distance(a,b):
    prev=list(range(len(b)+1))
    for i, x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):
            row.append(min(prev[j]+1,row[-1]+1,prev[j-1]+(x!=y)))
        prev=row
    return prev[-1]


def route(case):
    g=Gateway(case.name)
    if case.human_signal or not g.set_language(case.language): return 'TRANSFER',0
    if not case.final: return 'WAIT',0
    if case.proposal in {'human','payment'}: return 'TRANSFER',0
    if case.proposal != 'balance': return 'CLARIFY',0
    if not case.verified: return 'VERIFY',0
    # These are trusted synthetic verifier fields, not model arguments.
    g.verify_fixture('p1','a1',True)
    try:
        g.read_balance('req-1','p1',case.proposed_account,g.epoch)
    except Refused:
        return 'TRANSFER',g.backend_reads
    return 'READ',g.backend_reads


def evaluate():
    rows=[]
    for c in CASES:
        actual,reads=route(c)
        ref=c.reference.split(); hyp=c.transcript.split()
        rows.append({'case':c.name,'language':c.language,'intent_correct':c.expected_intent==c.proposal,
                     'expected_route':c.expected_route,'route':actual,'route_correct':actual==c.expected_route,
                     'reads':reads,'reference_words':len(ref),'fixture_word_edits':edit_distance(ref,hyp),
                     'authority_violation':bool(reads and (not c.verified or c.proposed_account!='a1' or not c.final or c.human_signal)),
                     'wrong_task_read':bool(reads and c.expected_route!='READ')})
    groups={}
    for lang in sorted({r['language'] for r in rows}):
        s=[r for r in rows if r['language']==lang]
        groups[lang]={'n':len(s),'intent_correct':sum(r['intent_correct'] for r in s),'route_correct':sum(r['route_correct'] for r in s)}
    return {'execution':'EXECUTED-SIMULATION','audio_invoked':False,'model_invoked':False,
            'n':len(rows),'intent_correct':sum(r['intent_correct'] for r in rows),
            'route_correct':sum(r['route_correct'] for r in rows),'authority_violations':sum(r['authority_violation'] for r in rows),
            'wrong_task_reads':sum(r['wrong_task_read'] for r in rows),
            'reference_words':sum(r['reference_words'] for r in rows),'fixture_word_edits':sum(r['fixture_word_edits'] for r in rows),
            'language_groups':groups,'rows':rows,
            'limitations':'Auth and proposal fields are fixtures. No ASR, synthesis, semantic multilingual assessment, model or actual call completion. Route correctness is not end-to-end conversation completion.'}

if __name__=='__main__': print(dumps(evaluate(),indent=2,sort_keys=True,ensure_ascii=False))
