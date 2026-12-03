def sql_guard(sql: str) -> tuple[bool, str]:
    s = sql.strip().rstrip(";")
    if not re.match(r"(?is)^\s*select\b", s) or ";" in s:
        return False, "only a single SELECT is allowed"
    if re.search(r"(?i)\b(insert|update|delete|drop|alter|attach|pragma|create)\b", s):
        return False, "write or DDL keyword"
    tabs = set(t.lower() for t in re.findall(r"(?i)\b(?:from|join)\s+([a-z_][a-z0-9_]*)", s))
    if not tabs <= ALLOWED_TABLES:
        return False, f"table not allowed: {sorted(tabs - ALLOWED_TABLES)}"
    return True, "ok"
