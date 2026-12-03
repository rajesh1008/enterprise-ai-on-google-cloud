# gcplab/documents/pipeline.py (abridged)
PC = re.compile(r"^[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]{2}$")

def validate(typ, got, statement_totals=None):
    bad = []
    if got.get("postcode") and not PC.match(norm("postcode", got["postcode"])):
        bad.append("postcode: format")
    if typ == "statement" and statement_totals:
        o, c = dec(got["opening_balance"]), dec(got["closing_balance"])
        i, x = dec(statement_totals["money_in"]), dec(statement_totals["money_out"])
        if abs(o + i - abs(x) - c) > Decimal("0.01"):
            bad.append("balances: opening + in - out != closing")
    if typ == "form_1998":
        dob, signed = date(got["date_of_birth"]), date(got["date_signed"])
        if dob and signed and not 16 <= (signed - dob).days / 365.25 <= 100:
            bad.append("date_of_birth: age at signing outside 16-100 (two-digit year?)")
    if typ == "utility_bill" and (TODAY - date(got["bill_date"])).days > 92:
        bad.append("bill_date: older than three months")
    ...
    return bad
