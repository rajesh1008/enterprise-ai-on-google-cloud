>>> placement.check(placement.injected(placement.MANIFEST_RUNTIME))
{'platform': 'Agent Runtime', 'stores': 4, 'verdict': 'BLOCK',
 'findings': [{'kind': 'sessions',
   'resource': 'Cloud SQL Postgres (session_service_uri in env var)',
   'severity': 'BLOCK',
   'why': ['project shared-dev-tools is outside perimeter halcyon-agents',
           'location us-central1 is not approved',
           'service sqladmin.googleapis.com is not restricted by the perimeter']}]}
