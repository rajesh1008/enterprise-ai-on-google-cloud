# gcplab/a2a_flow/identity.py (excerpt): narrow a parent token for one hop.
def exchange(parent: str, actor: str, audience: str, scopes: list[str]) -> str:
    p = _dec(parent)
    extra = sorted(set(scopes) - set(p["scp"]))
    if extra:
        raise PermissionError(f"scope escalation refused: {extra}")
    if len(p["act"]) + 1 > MAX_DEPTH:
        raise PermissionError("delegation chain too deep")
    return _enc({"sub": p["sub"], "act": p["act"] + [actor], "aud": audience, "scp": sorted(scopes),
                 "case": p["case"], "exp": min(p["exp"], int(time.time()) + 300)})
