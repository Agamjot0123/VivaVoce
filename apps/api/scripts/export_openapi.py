"""python -m scripts.export_openapi > openapi.json"""
import json

from app.main import app

print(json.dumps(app.openapi(), indent=1))
