with tx(sink_path) as db:
    current = db.execute(
        'SELECT owner,fence FROM authority'
    ).fetchone()
    if tuple(current) != (owner, fence):
        raise Denied('stale sink fence')
    # Idempotency lookup and effect write belong inside this same transaction.
