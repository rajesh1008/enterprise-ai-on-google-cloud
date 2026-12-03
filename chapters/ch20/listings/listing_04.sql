with fabric.tx() as connection:
    # In the full method, identity and release checks precede this calculation.
    totals = fabric._totals(connection, tenant)
    reserve = requested_max_units * route_unit_price
    if totals['outstanding'] >= tenant_quota:
        raise Denied('outstanding quota exhausted')
    if totals['spent'] + totals['reserved'] + reserve > tenant_budget:
        raise Denied('budget exhausted')
    # The full method inserts the job and audit event in this transaction.
