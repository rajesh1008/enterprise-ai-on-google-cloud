# Design sketch only. Never use shared credentials with broader scope than the caller.
# Use a reviewed materialised fact grain and independently restricted warehouse access.
view: cfo_fact {
  sql_table_name: `example-project.finance.cfo_reviewed_fact` ;;
  dimension: fact_key { primary_key: yes type: string sql: ${TABLE}.fact_key ;; }
  dimension: branch { type: string sql: ${TABLE}.branch ;; }
  dimension: tenant { type: string sql: ${TABLE}.tenant ;; }
  dimension: month { type: string sql: ${TABLE}.month ;; }
  measure: revenue_pence { type: sum sql: ${TABLE}.interest + ${TABLE}.fees ;; }
  measure: opex_pence { type: sum sql: ${TABLE}.opex ;; }
  measure: cost_income_pct { type: number sql: 100 * SAFE_DIVIDE(${opex_pence}, ${revenue_pence}) ;; }
}
# In the model file, use the correctly scoped connection and include the view:
explore: cfo_fact {
  access_filter: { field: cfo_fact.tenant user_attribute: finance_tenant }
  access_filter: { field: cfo_fact.branch user_attribute: finance_branch_scope }
}
