import json
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[2]


def load_factors(scenario, stakeholder_set):
    with open(PROJECT_DIR / 'data/scenarios.json', encoding='utf-8') as f:
        scenarios = json.load(f)
    with open(PROJECT_DIR / 'data/stakeholder_sets.json', encoding='utf-8') as f:
        stakeholder_sets = json.load(f)

    stakeholders = stakeholder_sets[stakeholder_set]
    if not stakeholders:
        raise ValueError(f'Stakeholder set {stakeholder_set} is empty.')

    return {
        'scenario': scenarios[scenario]['description'],
        'scenario_name': scenarios[scenario]['name'],
        'stakeholders': stakeholders,
    }


def load_prompts(path):
    with open(path, encoding='utf-8') as f:
        prompts = json.load(f)
    return {name: ' '.join(parts) for name, parts in prompts.items()}
