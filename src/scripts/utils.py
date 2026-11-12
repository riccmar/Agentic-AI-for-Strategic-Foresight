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


def load_keydrivers(scenario, keydrivers):
    if (
        not isinstance(keydrivers, list) or len(keydrivers) != 2
        or any(type(driver_id) is not int or driver_id < 1 for driver_id in keydrivers)
        or keydrivers[0] == keydrivers[1]
    ):
        raise ValueError('keydrivers must contain exactly two distinct positive integer candidate positions.')

    path = PROJECT_DIR / 'data/drivers.json'
    with open(path, encoding='utf-8') as f:
        scenarios = json.load(f)
    if scenario not in scenarios:
        raise ValueError(f'No candidate drivers are defined for scenario {scenario!r}.')

    candidates = scenarios[scenario]['candidates']
    selected = []
    for driver_id in keydrivers:
        if driver_id > len(candidates):
            raise ValueError(f'Candidate {driver_id} does not exist for scenario {scenario!r}.')
        driver = candidates[driver_id - 1]
        if not isinstance(driver.get('name'), str) or not driver['name'].strip():
            raise ValueError(f'Candidate {driver_id} must have a nonempty name.')

        endpoints = driver.get('endpoints')
        if not isinstance(endpoints, dict) or set(endpoints) != {'low', 'high'}:
            raise ValueError(f'Candidate {driver_id} must define low and high endpoints.')
        for endpoint_name, endpoint in endpoints.items():
            if not isinstance(endpoint, dict) or any(
                not isinstance(endpoint.get(field), str) or not endpoint[field].strip()
                for field in ('label', 'description')
            ):
                raise ValueError(f'Candidate {driver_id}: {endpoint_name} needs a nonempty label and description.')
        if endpoints['low']['label'].strip() == endpoints['high']['label'].strip():
            raise ValueError(f'Candidate {driver_id} must have different endpoint labels.')

        selected.append({'id': driver_id, **driver})

    return selected
