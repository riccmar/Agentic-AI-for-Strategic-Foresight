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
        'scenario_name': scenario,
        'stakeholders': stakeholders,
    }


def load_prompts(path):
    with open(path, encoding='utf-8') as f:
        prompts = json.load(f)
    return {name: ' '.join(parts) for name, parts in prompts.items()}


def load_keydrivers(scenario):
    path = PROJECT_DIR / 'data/scenarios.json'
    with open(path, encoding='utf-8') as f:
        scenarios = json.load(f)
    if scenario not in scenarios or not scenarios[scenario].get('keydrivers'):
        raise ValueError(f'No key drivers are defined for scenario {scenario!r}.')

    drivers = scenarios[scenario]['keydrivers']
    if not isinstance(drivers, list) or len(drivers) != 2:
        raise ValueError(f'Scenario {scenario!r} must define exactly two key drivers in X, Y order.')

    validated = []
    for driver_id, driver in enumerate(drivers, start=1):
        if not isinstance(driver, dict) or not isinstance(driver.get('name'), str) or not driver['name'].strip():
            raise ValueError(f'Driver {driver_id} must have a nonempty name.')

        endpoints = driver.get('endpoints')
        if not isinstance(endpoints, dict) or set(endpoints) != {'low', 'high'}:
            raise ValueError(f'Driver {driver_id} must define low and high endpoints.')
        for endpoint_name, endpoint in endpoints.items():
            if not isinstance(endpoint, dict) or any(
                not isinstance(endpoint.get(field), str) or not endpoint[field].strip()
                for field in ('label', 'description')
            ):
                raise ValueError(f'Driver {driver_id}: {endpoint_name} needs a nonempty label and description.')
        if endpoints['low']['label'].strip() == endpoints['high']['label'].strip():
            raise ValueError(f'Driver {driver_id} must have different endpoint labels.')

        validated.append({'id': driver_id, **driver})

    return validated
