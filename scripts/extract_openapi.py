import json
import os
import sys

os.environ['CACHE_ISOLATION_SECRET'] = 'dummy'
os.environ['TEST_MODE'] = 'true'

from api.gateway import app

with open('openapi.json', 'w', encoding='utf-8') as f:
    json.dump(app.openapi(), f, ensure_ascii=False, indent=2)

print('OpenAPI spec extracted.')
