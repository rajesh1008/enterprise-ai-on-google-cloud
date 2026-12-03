"""Documented design sketch; no invocation or installed BigQuery SDK in this lab.
Scope-specific authorised views and credentials must be provisioned and validated separately.
Do not call this against a production project. No default credentials or auto-execution.
"""
from gcplab_ext.analytics.cfo import parse, compile_plan, Refusal

def reviewed_statement(request, principal, view_by_scope):
    plan=parse(request,principal)
    # Deployment configuration maps subject/tenant and grant revision to a reviewed view.
    # That view must enforce branch/column permissions independently of this gateway.
    view=view_by_scope[(principal.subject,principal.tenant,principal.revision,plan.metric)]
    import re
    if not re.fullmatch(r'[a-z][a-z0-9-]{2,62}\.[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*',view):raise Refusal('invalid reviewed view identifier')
    sql=compile_plan(plan).replace('FROM scoped_facts',f'FROM `{view}` WHERE month BETWEEN @start AND @end'+(' AND branch = @branch' if plan.branch else ''))
    params={'start':plan.start,'end':plan.end}
    if plan.branch:params['branch']=plan.branch
    return sql,params

def plan_dry_run(client, sql, params, *, location, max_bytes):
    # Static only: must receive reviewed_statement output, not model SQL.
    # Do not rely on a zero dry-run estimate for row-filtered/federated sources.
    from google.cloud import bigquery
    qp=[bigquery.ScalarQueryParameter(k,'STRING',v) for k,v in params.items()]
    cfg=bigquery.QueryJobConfig(dry_run=True,use_query_cache=False,query_parameters=qp,maximum_bytes_billed=max_bytes)
    job=client.query(sql,job_config=cfg,location=location)
    estimate=job.total_bytes_processed
    if estimate is None or estimate<=0 or estimate>max_bytes:raise Refusal('unknown or unacceptable scan estimate; manual review')
    return estimate
# A real executor would recheck grant/snapshot, reserve budget atomically, use a reviewed
# job configuration with the same parameters and maximum_bytes_billed, then reconcile
# actual job metadata, result cap and policy before delivery. Deliberately not provided
# as an automatic deployment or a callable unrestricted execution endpoint.
