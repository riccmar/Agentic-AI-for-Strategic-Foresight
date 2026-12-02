import json
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[2]
TASKS_PATH = PROJECT_DIR / 'data/tasks.json'
DOMAINS_PATH = PROJECT_DIR / 'data/domains.json'
STAKEHOLDER_PATH = PROJECT_DIR / 'data/stakeholder_sets.json'


def load_domain_data(domain, stakeholder_set):
    with DOMAINS_PATH.open(encoding='utf-8') as f:
        domain_definition = json.load(f)[domain]
    if not domain_definition:
        raise ValueError(f'Domain {domain!r} is not defined.')

    with STAKEHOLDER_PATH.open(encoding='utf-8') as f:
        stakeholders = json.load(f)[stakeholder_set]
    if not stakeholders:
        raise ValueError(f'Stakeholder set {stakeholder_set!r} is empty.')

    scenarios = domain_definition['scenarios']
    ids = [entry['quadrant-id'] for entry in scenarios]
    if len(ids) != 4 or any(type(q) is not int for q in ids) or set(ids) != {1, 2, 3, 4}:
        raise ValueError(f'Domain {domain!r} must define quadrants 1 to 4 exactly once.')

    return {
        'domain': domain,
        'guiding_question': domain_definition.get('guiding_question'),
        'stakeholders': stakeholders,
        'scenarios': {entry['quadrant-id']: entry for entry in scenarios},
    }


def prepare_scenario_data(domain_data, quadrant_id):
    domain = domain_data['domain']
    selected_scenario = domain_data['scenarios'][quadrant_id]
    narrative = selected_scenario['scenario']
    if not isinstance(narrative, str) or not narrative.strip():
        raise ValueError(f'Fill in the scenario text for {domain!r}, quadrant {quadrant_id}, in data/domains.json.')

    return {
        'domain': domain,
        'guiding_question': domain_data['guiding_question'],
        'stakeholders': domain_data['stakeholders'],
        'quadrant_id': selected_scenario['quadrant-id'],
        'scenario': narrative,
        'scenario_name': selected_scenario['name'],
        'endpoint_values': selected_scenario['endpoint-values'],
    }


def load_prompts(path):
    with open(path, encoding='utf-8') as f:
        prompts = json.load(f)
    return {name: ' '.join(parts) for name, parts in prompts.items()}


def load_tasks():
    if not TASKS_PATH.exists():
        raise FileNotFoundError(f'{TASKS_PATH} does not exist. Please create it with the appropriate task definitions.')
    with TASKS_PATH.open(encoding='utf-8') as f:
        tasks = json.load(f)
    if not isinstance(tasks, dict):
        raise ValueError('data/tasks.json must contain a JSON object keyed by task name.')
    return tasks


def decode_response_object(pairs):
    entry = {}
    for field, value in pairs:
        if field in entry:
            raise ValueError(f'Repeated field {field!r}.')
        entry[field] = value

    return entry
