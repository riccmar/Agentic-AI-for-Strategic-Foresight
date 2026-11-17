import json
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[2]

DOMAINS_PATH = PROJECT_DIR / 'data/domains.json'
STAKEHOLDER_PATH = PROJECT_DIR / 'data/stakeholder_sets.json'
RUNS_PATH = PROJECT_DIR / 'data/runs/generation/2x2matrix'


def load_factors(domain, stakeholder_set, method):
    with open(DOMAINS_PATH, encoding='utf-8') as f:
        domains = json.load(f)
    with open(STAKEHOLDER_PATH, encoding='utf-8') as f:
        stakeholder_sets = json.load(f)

    stakeholders = stakeholder_sets[stakeholder_set]
    if not stakeholders:
        raise ValueError(f'Stakeholder set {stakeholder_set} is empty.')

    return {
        'domain': domain,
        'guiding_question': domains[domain].get('guiding_question'),
        'time_horizon': domains[domain].get('time_horizon'),
        'intended_user': domains[domain].get('intended_user'),
        'geographic_scope': domains[domain].get('geographic_scope'),
        'scenario': domains[domain].get('scenario'),
        'stakeholders': stakeholders,
        'keydrivers': load_keydrivers(domain) if method == '2x2matrix' else None
    }


def load_prompts(path):
    with open(path, encoding='utf-8') as f:
        prompts = json.load(f)
    return {name: ' '.join(parts) for name, parts in prompts.items()}


def load_keydrivers(domain):
    with open(DOMAINS_PATH, encoding='utf-8') as f:
        domains = json.load(f)
    if domain not in domains or not domains[domain].get('keydrivers'):
        raise ValueError(f'No key drivers are defined for domain {domain!r}.')

    drivers = domains[domain]['keydrivers']
    if not isinstance(drivers, list) or len(drivers) != 2:
        raise ValueError(f'Domain {domain!r} must define exactly two key drivers in X, Y order.')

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

def prepare_scenario_inputs(task, quadrant_id=None):
    mode = task.get('scenario_mode')
    if mode not in ('original', 'generated'):
        raise ValueError('scenario_mode must be original or generated.')

    factors = load_factors(task['domain'], task['stakeholder_set'], task['method'])
    if mode == 'original':
        scenario = factors['scenario']

        if not isinstance(scenario, str) or not scenario.strip():
            raise ValueError(f'Domain {task["domain"]!r} needs a nonempty original scenario.')
        
        factors['scenarios'] = {stakeholder_id: scenario for stakeholder_id in factors['stakeholders']}
        return factors, {'scenario_mode': mode, 'scenario_run': None, 'quadrant_id': None}

    if type(quadrant_id) is not int or quadrant_id not in (1, 2, 3, 4):
        raise ValueError('quadrant_id must be an integer from 1 to 4.')
    
    scenario_run = task.get('scenario_run')
    if not isinstance(scenario_run, str) or not scenario_run.strip():
        raise ValueError('Generated mode requires a scenario_run file path.')
    
    source_path = RUNS_PATH / scenario_run
    with source_path.open(encoding='utf-8') as f:
        source = json.load(f)
    if not isinstance(source, dict) or source.get('method') != '2x2matrix' or source.get('status') != 'complete':
        raise ValueError('scenario_run must contain a completed 2x2matrix run.')
    if source.get('domain') != task['domain']:
        raise ValueError('The matrix run domain does not match the selected domain.')
    if source.get('stakeholder_set') != task['stakeholder_set']:
        raise ValueError('The matrix run stakeholder set does not match the selected set.')
    agents = source.get('agents')
    if not isinstance(agents, dict) or set(agents) != set(factors['stakeholders']):
        raise ValueError('The matrix run must contain exactly the selected stakeholder IDs.')

    scenarios = {}
    for stakeholder_id, agent in agents.items():
        entries = agent.get('scenarios') if isinstance(agent, dict) else None
        entry = entries.get(str(quadrant_id)) if isinstance(entries, dict) else None
        if not isinstance(entry, dict) or type(entry.get('quadrant-id')) is not int or entry['quadrant-id'] != quadrant_id:
            raise ValueError(f'Missing or invalid quadrant {quadrant_id} for {stakeholder_id}.')

        scenario = entry.get('scenario')
        if not isinstance(scenario, str) or not scenario.strip():
            raise ValueError(f'Empty scenario for {stakeholder_id}, quadrant {quadrant_id}.')
        scenarios[stakeholder_id] = scenario

    context = {'scenario_mode': mode, 'scenario_run': scenario_run, 'quadrant_id': quadrant_id}
    return {**factors, 'scenarios': scenarios}, context
