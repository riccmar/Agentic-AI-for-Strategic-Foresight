import json
import re
from pathlib import Path

from plurals.agent import Agent
from plurals.deliberation import Ensemble

from scripts.usage_monitor import AgentUsageCallback
from scripts.utils import load_prompts


QUADRANTS = {
    1: {'x_endpoint': 'low',  'y_endpoint': 'low'},
    2: {'x_endpoint': 'low',  'y_endpoint': 'high'},
    3: {'x_endpoint': 'high', 'y_endpoint': 'low'},
    4: {'x_endpoint': 'high', 'y_endpoint': 'high'},
}


def build_quadrants():
    return [
        {'quadrant-id': quadrant_id, **endpoints}
        for quadrant_id, endpoints in QUADRANTS.items()
    ]


def prepare_prompt(factors, prompts, quadrants):
    for field in ('guiding_question', 'time_horizon'):
        if not isinstance(factors.get(field), str) or not factors[field].strip():
            raise ValueError(f'Domain {factors["domain"]!r} needs a nonempty {field}.')

    axes = {
        axis: {'name': driver['name'], 'endpoints': driver['endpoints']}
        for axis, driver in zip(('x', 'y'), factors['keydrivers'])
    }
    template = '\n\n'.join(section for section in prompts.values() if section)
    return template.format(
        guiding_question=factors['guiding_question'],
        time_horizon=factors['time_horizon'],
        drivers=json.dumps(axes, ensure_ascii=False),
        quadrants=json.dumps(quadrants, ensure_ascii=False),
    )


def run_2x2matrix(factors, model, reasoning_effort, temperature, usage_monitor, on_failed=None):
    prompts = load_prompts(Path(__file__).with_name('prompts.json'))
    quadrants = build_quadrants()
    prompt = prepare_prompt(factors, prompts, quadrants)
    matrix = {
        'stage': 'scenario_narratives',
        'guiding_question': factors['guiding_question'],
        'time_horizon': factors['time_horizon'],
        'keydrivers': factors['keydrivers'],  # First driver is X, second is Y.
        'quadrants': quadrants
    }

    model_kwargs = {'reasoning_effort': reasoning_effort}
    if temperature is not None:
        model_kwargs['temperature'] = temperature

    agents = {}
    for stakeholder_id, stakeholder in factors['stakeholders'].items():
        callback = AgentUsageCallback(usage_monitor, stakeholder_id)
        agents[stakeholder_id] = Agent(
            persona=stakeholder['description'],
            persona_template='default',
            task=prompt,
            model=model,
            kwargs={
                **model_kwargs,
                'success_callback': [callback],
                'failure_callback': [callback],
            },
        )

    structure = Ensemble(agents=list(agents.values()))
    usage_monitor.expect_round()
    structure.process()

    responses = {}
    for stakeholder_id, agent in agents.items():
        raw_response = agent.responses[-1] if agent.responses else None
        
        try:
            scenarios = parse_scenarios(raw_response)
        except ValueError as error:
            message = f'Invalid 2x2 scenarios from {stakeholder_id}; run was not accepted.\n{error}'
            if on_failed is not None:
                usage_monitor.wait_for_callbacks()
                failure = {
                    **matrix,
                    'status': 'failed',
                    'failed_stakeholder': stakeholder_id,
                    'error': str(error),
                    'agents': {
                        agent_id: {
                            'system_instructions': failed_agent.system_instructions,
                            'raw_response': failed_agent.responses[-1] if failed_agent.responses else None,
                        }
                        for agent_id, failed_agent in agents.items()
                    },
                }
                try:
                    on_failed(failure)
                except OSError as save_error:
                    message += f'\nCould not save failure diagnostics: {save_error}\nRaw response:\n{raw_response}'
            else:
                message += f'\nRaw response:\n{raw_response}'
            raise RuntimeError(message) from error

        responses[stakeholder_id] = {
            'system_instructions': agent.system_instructions,
            'scenarios': scenarios,
        }

    return {**matrix, 'status': 'complete', 'agents': responses}


def decode_response_object(pairs):
    entry = {}
    for field, value in pairs:
        if field in entry:
            raise ValueError(f'Repeated field {field!r}.')
        entry[field] = value
    return entry


def parse_scenarios(response):
    if not isinstance(response, str) or not response.strip():
        raise ValueError('Expected a nonempty JSONL response with four scenarios.')

    scenarios = {}
    expected_fields = {'quadrant-id', 'name', 'scenario'}
    for line_number, line in enumerate(response.split('\n'), start=1):
        if not line.strip():
            continue
        
        try:
            scenario = json.loads(line, object_pairs_hook=decode_response_object)
        except ValueError as error:
            raise ValueError(f'Line {line_number}: {error}') from error

        if not isinstance(scenario, dict) or set(scenario) != expected_fields:
            raise ValueError(f'Line {line_number} must contain exactly {sorted(expected_fields)}.')
        quadrant_id = scenario['quadrant-id']
        if type(quadrant_id) is not int or quadrant_id not in (1, 2, 3, 4):
            raise ValueError(f'Line {line_number}: quadrant-id must be an integer from 1 to 4.')
        if str(quadrant_id) in scenarios:
            raise ValueError(f'Line {line_number}: repeated quadrant-id {quadrant_id}.')
        for field in ('name', 'scenario'):
            if not isinstance(scenario[field], str) or not scenario[field].strip():
                raise ValueError(f'Line {line_number}: {field} must be a nonempty string.')
        narrative = scenario['scenario'].strip().replace('\r\n', '\n')
        if len(re.split(r'\n(?:[ \t]*\n)+', narrative)) != 3:
            raise ValueError(f'Line {line_number}: scenario must contain three paragraphs separated by blank lines.')
        scenarios[str(quadrant_id)] = scenario

    missing = set('1234') - scenarios.keys()
    if missing:
        raise ValueError(f'Missing scenarios for quadrant IDs {sorted(missing)}.')
    
    return {str(quadrant_id): scenarios[str(quadrant_id)] for quadrant_id in range(1, 5)}
