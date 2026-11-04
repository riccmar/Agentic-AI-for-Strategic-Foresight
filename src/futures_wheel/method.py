import json
from copy import deepcopy
from pathlib import Path

from plurals.agent import Agent
from plurals.deliberation import Ensemble

from scripts.usage_monitor import AgentUsageCallback
from scripts.utils import load_prompts


EXPECTED_FIELDS = {
    1: {'first-order-id', 'first-order-implication'},
    2: {'first-order-id', 'second-order-id', 'second-order-implication'},
    3: {'first-order-id', 'second-order-id', 'systemic-consequence-id', 'systemic-consequence', 'significant-impact'},
}


def run_futures_wheel(factors, model, reasoning_effort, temperature, usage_monitor, on_round_completed=None):
    prompts = load_prompts(Path(__file__).with_name('prompts.json'))
    responses = {}

    for round_number in range(1, 4):
        print(f'Running round {round_number} of {3}')
        stakeholder_prompts = prepare_stakeholder_prompts(factors, prompts, round_number, responses)

        agents = run_round(
            factors['stakeholders'], stakeholder_prompts,
            model, reasoning_effort, temperature,
            usage_monitor, round_number,
        )

        round_responses = {}
        for stakeholder_id, agent in agents.items():
            if not agent.responses or not agent.responses[-1]:
                raise RuntimeError(f'No round {round_number} response from {stakeholder_id}; round was not saved.')

            try:
                if round_number == 1:
                    consequences = parse_first_order(agent.responses[-1])
                elif round_number == 2:
                    consequences = parse_second_order(agent.responses[-1], responses[stakeholder_id]['consequences'],)
                else:
                    consequences = parse_third_order(agent.responses[-1], responses[stakeholder_id]['consequences'],)
            except ValueError as error:
                raise RuntimeError(
                    f'Invalid round {round_number} response from {stakeholder_id}; round was not saved. {error}'
                ) from error

            round_responses[stakeholder_id] = {
                'system_instructions': agent.system_instructions,
                'prompts': {
                    **responses.get(stakeholder_id, {}).get('prompts', {}),
                    f'round_{round_number}': stakeholder_prompts[stakeholder_id],
                },
                'consequences': consequences,
            }

        responses = round_responses
        generated = {
            'status': 'complete' if round_number == 3 else 'incomplete',
            'completed_round': round_number,
            'agents': responses,
        }
        usage_monitor.wait_for_callbacks()
        usage_monitor.print_summary(round_number=round_number)
        if round_number < 3 and on_round_completed is not None:
            on_round_completed(generated)

    return generated


def run_round(stakeholders, prompts, model, reasoning_effort, temperature, usage_monitor, round_number):
    model_kwargs = {'reasoning_effort': reasoning_effort}
    if temperature is not None:
        model_kwargs['temperature'] = temperature

    agents = {}
    for stakeholder_id, stakeholder in stakeholders.items():
        callback = AgentUsageCallback(usage_monitor, stakeholder_id, round_number)
        agents[stakeholder_id] = Agent(
            persona=stakeholder['description'],
            persona_template='default',
            task=prompts[stakeholder_id],
            model=model,
            kwargs={
                **model_kwargs,
                'success_callback': [callback],
                'failure_callback': [callback],
            },
        )

    structure = Ensemble(agents=list(agents.values()))
    usage_monitor.expect_round(round_number)
    structure.process()

    return agents


def prepare_stakeholder_prompts(factors, prompts, round_number, previous_responses=None):
    stakeholder_prompts = {}
    for stakeholder_id in factors['stakeholders']:
        if round_number == 1:
            round_input = factors['scenario']
        else:
            paths = []
            for first in previous_responses[stakeholder_id]['consequences'].values():
                first_path = {
                    'scenario': factors['scenario'],
                    'first-order-id': first['id'],
                    'first-order-implication': first['text'],
                }

                if round_number == 2:
                    paths.append(first_path)
                else:
                    for second in first['next_order'].values():
                        paths.append({
                            **first_path,
                            'second-order-id': second['id'],
                            'second-order-implication': second['text'],
                        })

            round_input = json.dumps(paths, ensure_ascii=False)

        stakeholder_prompts[stakeholder_id] = ' '.join([
            prompts[f'agent_task{round_number}'], prompts[f'agent_format{round_number}'],
            prompts[f'agent_input{round_number}'], round_input,
        ]).strip()

    return stakeholder_prompts


def parse_first_order(response):
    entries = parse_jsonl(
        response,
        expected_fields=EXPECTED_FIELDS[1],
        id_field='first-order-id',
        text_fields=('first-order-implication',),
    )

    consequences = {}
    for _, consequence in entries:
        node_id = consequence['first-order-id']
        text = consequence['first-order-implication']

        consequences[str(node_id)] = {'id': node_id, 'text': text, 'next_order': {}}

    return consequences


def parse_second_order(response, first_order):
    entries = parse_jsonl(
        response,
        expected_fields=EXPECTED_FIELDS[2],
        id_field='second-order-id',
        text_fields=('second-order-implication',),
        consecutive_ids=False,
    )

    # Build a new tree so an invalid round cannot modify the previous snapshot.
    consequences = {
        first_id: {**node, 'next_order': {}}
        for first_id, node in first_order.items()
    }

    seen_ids = set()
    for line_number, consequence in entries:
        parent_id = consequence['first-order-id']
        if type(parent_id) is not int or str(parent_id) not in first_order:
            raise ValueError(f'Line {line_number} must reference a supplied integer first-order-id.')
        source_key = (parent_id, consequence['second-order-id'])
        if source_key in seen_ids:
            raise ValueError(f'Line {line_number} repeats a second-order-id under first-order-id {parent_id}.')
        seen_ids.add(source_key)

        children = consequences[str(parent_id)]['next_order']
        node_id = len(children) + 1
        text = consequence['second-order-implication']

        children[str(node_id)] = {
            'id': node_id, 'text': text, 'next_order': {},
        }

    missing_paths = [first_id for first_id, node in consequences.items() if not node['next_order']]
    if missing_paths:
        raise ValueError(f'Missing second-order consequences for first-order IDs {missing_paths}.')

    return consequences


def parse_third_order(response, second_order):
    entries = parse_jsonl(
        response,
        expected_fields=EXPECTED_FIELDS[3],
        id_field='systemic-consequence-id',
        text_fields=('systemic-consequence', 'significant-impact'),
        consecutive_ids=False,
    )

    # Keep the validated round-2 tree intact until the whole round succeeds.
    consequences = deepcopy(second_order)

    seen_ids = set()
    for line_number, consequence in entries:
        first_id = consequence['first-order-id']
        second_id = consequence['second-order-id']
        if (
            type(first_id) is not int or type(second_id) is not int
            or str(first_id) not in consequences
            or str(second_id) not in consequences[str(first_id)]['next_order']
        ):
            raise ValueError(f'Line {line_number} must reference a supplied integer first-order-id and second-order-id pair.')

        source_key = (first_id, second_id, consequence['systemic-consequence-id'])
        if source_key in seen_ids:
            raise ValueError(f'Line {line_number} repeats a systemic-consequence-id under path {(first_id, second_id)}.')
        seen_ids.add(source_key)

        children = consequences[str(first_id)]['next_order'][str(second_id)]['next_order']
        node_id = len(children) + 1
        children[str(node_id)] = {
            'id': node_id,
            'systemic-consequence': consequence['systemic-consequence'],
            'significant-impact': consequence['significant-impact'],
        }

    missing_paths = [
        (first_id, second_id)
        for first_id, first in consequences.items()
        for second_id, second in first['next_order'].items()
        if not second['next_order']
    ]
    if missing_paths:
        raise ValueError(f'Missing systemic consequences for first-/second-order paths {missing_paths}.')

    return consequences


def parse_jsonl(response, expected_fields, id_field, text_fields, consecutive_ids=True):
    entries = []
    for line_number, line in enumerate(response.splitlines(), start=1):
        if not line.strip():
            continue

        try:
            consequence = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f'Line {line_number} is not valid JSON: {error.msg}.') from error

        if not isinstance(consequence, dict) or set(consequence) != expected_fields:
            raise ValueError(f'Line {line_number} must contain only {", ".join(sorted(expected_fields))}.')

        if type(consequence[id_field]) is not int or consequence[id_field] < 1:
            raise ValueError(f'Line {line_number} must have a positive integer {id_field}.')
        expected_id = len(entries) + 1
        if consecutive_ids and consequence[id_field] != expected_id:
            raise ValueError(f'Line {line_number} must have integer {id_field} {expected_id}.')
        
        for field in text_fields:
            if not isinstance(consequence[field], str) or not consequence[field].strip():
                raise ValueError(f'Line {line_number} must have a nonempty {field} string.')

        entries.append((line_number, consequence))

    if not entries:
        raise ValueError('The response contains no consequences.')

    return entries
