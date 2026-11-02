import json
import os
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[2]


def load_keys():
    with open(PROJECT_DIR / 'keys.json', encoding='utf-8') as f:
        keys = json.load(f)
    for name, value in keys.items():
        if value:
            os.environ[name] = value
