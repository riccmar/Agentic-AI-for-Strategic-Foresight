import json
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[2]

TOPICS_PATH = PROJECT_DIR / 'data/topics.json'
STAKEHOLDER_PATH = PROJECT_DIR / 'data/stakeholder_sets.json'


def load_factors(topic, stakeholder_set, method):
    with open(TOPICS_PATH, encoding='utf-8') as f:
        topics = json.load(f)
    with open(STAKEHOLDER_PATH, encoding='utf-8') as f:
        stakeholder_sets = json.load(f)

    stakeholders = stakeholder_sets[stakeholder_set]
    if not stakeholders:
        raise ValueError(f'Stakeholder set {stakeholder_set} is empty.')

    return {
        'scenario': topics[topic].get('scenario'),
        'topic': topic,
        'stakeholders': stakeholders,
        'keydrivers': load_keydrivers(topic) if method == '2x2matrix' else None
    }


def load_prompts(path):
    with open(path, encoding='utf-8') as f:
        prompts = json.load(f)
    return {name: ' '.join(parts) for name, parts in prompts.items()}


def load_keydrivers(topic):
    with open(TOPICS_PATH, encoding='utf-8') as f:
        topics = json.load(f)
    if topic not in topics or not topics[topic].get('keydrivers'):
        raise ValueError(f'No key drivers are defined for topic {topic!r}.')

    drivers = topics[topic]['keydrivers']
    if not isinstance(drivers, list) or len(drivers) != 2:
        raise ValueError(f'Topic {topic!r} must define exactly two key drivers in X, Y order.')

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
