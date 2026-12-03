home, exc = _where(locations, policy)
if data != "none" and content and verdict != "DEFER":
    if not locations:
        if need.get("service") == "grounding_google_search" \
           or "data location" in notes.lower():
            verdict = "BLOCK" if data == "customer" else "EXCEPTION"
        else:
            verdict = "VERIFY"   # the catalog does not say where it runs
    elif home:
        pass
    elif exc:
        verdict = "DEFER" if (data == "customer"
                  and policy["customer_data_requires_home"]) else "EXCEPTION"
    else:
        verdict = "BLOCK"        # only outside allowed locations
