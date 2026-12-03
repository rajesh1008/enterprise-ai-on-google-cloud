for table, col in (("sessions", "user_key"), ("memory", "customer_key"), ("case_state", "customer_key")):
    n = c.execute(f"select count(*) from {table} where {col}=?", (ck,)).fetchone()[0]
    c.execute(f"delete from {table} where {col}=?", (ck,))
    left = c.execute(f"select count(*) from {table} where {col}=?", (ck,)).fetchone()[0]
    steps[table] = {"found": n, "deleted": n - left, "remaining": left}
