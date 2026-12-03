-- Monthly AI charges for the KYC flow, by SKU, from the standard billing export.
SELECT
  sku.description                         AS sku,
  SUM(cost)                               AS cost_usd,
  SUM(usage.amount)                       AS usage_amount,
  ANY_VALUE(usage.unit)                   AS usage_unit
FROM `halcyon-billing.billing_export.gcp_billing_export_v1_XXXXXX`
WHERE invoice.month = '202611'
  AND project.id = 'hal-kyc-prod'
  AND service.description = 'Vertex AI'
  AND EXISTS (SELECT 1 FROM UNNEST(labels) l
              WHERE l.key = 'flow' AND l.value = 'kyc-refresh')
GROUP BY sku
ORDER BY cost_usd DESC;
