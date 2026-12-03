"""An independently written synthetic training set for notice-of-correction typing.

Written without looking at the evaluation fixture's sentences, from the four type
definitions in Chapter 1. `contaminated=True` adds near-copies of evaluation texts, to
show how leakage inflates a tuned model's score.
"""
from __future__ import annotations
import json
import random
from pathlib import Path

LENDERS = ["Harbour Credit", "Kestrel Bank", "Millbrook Finance", "Oakline Mobile", "Ridgeway Utilities", "Saltmarsh Loans"]
YEARS = ["2018", "2019", "2020", "2021", "2022", "2023", "2024"]

TEMPLATES = {
    "lock": [
        "Please refuse all applications for credit in my name.",
        "I have placed a protective block on my file; no lender should open new accounts for me.",
        "Because of a gambling problem I do not wish to be given any further credit.",
        "Under no circumstances approve borrowing in my name. Decline any request.",
        "I am a victim of impersonation. Every application is fraudulent and should be turned down.",
        "My mental health means I cannot manage new debt. Please do not approve any credit for me until {year2}.",
        "No new loans, cards or overdrafts should be granted to me.",
    ],
    "password": [
        "Lenders must confirm the agreed security phrase with me before proceeding.",
        "Before any account is opened, call me and ask for my code word.",
        "A verification word has been set on this file. Ask for it first.",
        "Ring me to check my secret word before you approve anything.",
        "My file is protected by a passphrase which any lender must check with me by telephone.",
        "Identity fraud happened to me in {year}; verify me with my chosen password before lending.",
    ],
    "dispute": [
        "The missed payments with {lender} in {year} were the result of a bank error and should be removed.",
        "I never had an account with {lender}; this entry belongs to someone else.",
        "The default from {lender} was settled in {year} and is shown incorrectly as outstanding.",
        "{lender} has recorded the same debt twice on my file.",
        "My county court judgment was set aside in {year} and should no longer appear.",
        "The arrears on my {lender} account were due to a direct debit failure that {lender} has admitted.",
        "I am challenging the balance reported by {lender}; the amount is wrong.",
    ],
    "unclear": [
        "Please see my earlier correspondence.",
        "Call my daughter about this.",
        "Things were difficult in {year}.",
        "As per our phone call.",
        "I am unhappy with {lender}.",
        "Refer to reference {ref}.",
    ],
}


def build(n_per_class: int = 100, seed: int = 7, contaminated: bool = False,
          eval_path: Path | None = None) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for label, temps in TEMPLATES.items():
        for _ in range(n_per_class):
            t = rng.choice(temps)
            text = t.format(lender=rng.choice(LENDERS), year=rng.choice(YEARS),
                            year2=str(int(rng.choice(YEARS)) + 4), ref=rng.randint(1000, 9999))
            rows.append({"text": text, "label": label, "source": "synthetic-train"})
    if contaminated:
        ev = json.loads(Path(eval_path).read_text())
        for c in ev:
            rows.append({"text": c["noc_text"].replace(".", " .", 1), "label": c["expected_type"], "source": "LEAKED-eval"})
    rng.shuffle(rows)
    return rows
