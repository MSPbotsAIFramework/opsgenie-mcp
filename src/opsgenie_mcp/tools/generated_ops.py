"""Generated from the vendor OpenAPI spec by t725 gen_tools.py. Do not edit by hand."""
SPEC_VERSION = '2.0.0'
OPS = [{'name': 'opsgenie_authenticate_integration',
  'method': 'POST',
  'path': '/v2/integrations/authenticate',
  'cls': 'high_risk',
  'summary': 'Authenticate Integration. Authenticates integration with given type',
  'params': [],
  'body': {'kind': 'json', 'req': True, 'desc': 'JSON object with fields: type* (* = required)', 'ct': 'application/json'},
  'oid': 'authenticateIntegration'}]
