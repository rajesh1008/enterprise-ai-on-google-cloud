def repair_postcode(s):
    """Change only characters in positions where UK postcode grammar forbids them."""
    p = re.sub(r"\s", "", str(s or "")).upper()
    out, inn = p[:-3], p[-3:]
    inn = TO_DIGIT.get(inn[0], inn[0]) + "".join(TO_LETTER.get(c, c) for c in inn[1:])
    ...
