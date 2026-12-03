# gcplab/documents/pipeline.py (abridged)
FIELDS = {
  "statement":    ["holder_name", "sort_code", "account_number", "period_end",
                   "opening_balance", "closing_balance", "postcode"],
  "id_card":      ["surname", "given_names", "date_of_birth", "document_number", "expiry_date"],
  "utility_bill": ["holder_name", "address_line1", "postcode", "bill_date", "supplier"],
  "form_1998":    ["surname", "forenames", "date_of_birth", "address_line1", "postcode",
                   "passbook_number", "date_signed"],
}
HINT = {"closing_balance": "signed decimal, negative if overdrawn (DR, OD, minus or "
                           "parentheses), no currency symbol",
        "date_of_birth": "ISO YYYY-MM-DD with a four-digit year", ...}

def schema(typ):
    props = {f: {"type": "string", "description": HINT.get(f, "as printed")} for f in FIELDS[typ]}
    props["fields_unreadable"] = {"type": "array", "items": {"type": "string"},
        "description": "names of fields you could not read with certainty"}
    return {"type": "object", "properties": props,
            "required": FIELDS[typ] + ["fields_unreadable"]}
