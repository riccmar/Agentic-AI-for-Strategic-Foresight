import json
import re
from copy import deepcopy
from pathlib import Path

from plurals.agent import Agent
from plurals.deliberation import Ensemble

from moderator import load_moderator_prompts, run_moderator
from scripts.usage_monitor import AgentUsageCallback
from scripts.utils import load_prompts


EXPECTED_FIELDS = {
    1: {'first-order-id', 'first-order-implication'},
    2: {'first-order-id', 'second-order-id', 'second-order-implication'},
    3: {'first-order-id', 'second-order-id', 'systemic-consequence-id', 'systemic-consequence', 'significant-impact'},
}


def run_futures_wheel(factors, model, reasoning_effort, temperature, usage_monitor, on_round_completed=None, on_round_failed=None):
    prompts = load_prompts(Path(__file__).with_name('prompts.json'))
    moderator_prompts = load_moderator_prompts('futures_wheel')
    
    model_kwargs = {'reasoning_effort': reasoning_effort}
    if temperature is not None:
        model_kwargs['temperature'] = temperature

    responses = {}

    for round_number in range(1, 4):
        print(f'  ROUND {round_number} of {3}')
        stakeholder_prompts = prepare_stakeholder_prompts(factors, prompts, round_number, responses)

        agents = run_round(
            factors['stakeholders'], stakeholder_prompts,
            model, model_kwargs,
            usage_monitor, round_number,
        )

        round_responses = {}
        for stakeholder_id, agent in agents.items():
            raw_response = agent.responses[-1] if agent.responses else None
            
            try:
                if not raw_response:
                    raise ValueError('The agent returned no response.')
                if round_number == 1:
                    consequences = parse_first_order(raw_response)
                elif round_number == 2:
                    consequences = parse_second_order(raw_response, responses[stakeholder_id]['consequences'],)
                else:
                    consequences = parse_third_order(raw_response, responses[stakeholder_id]['consequences'],)
            except ValueError as error:
                message = (f'Invalid round {round_number} response from {stakeholder_id}; round was not accepted.\n{error}')
                if on_round_failed is not None:
                    usage_monitor.wait_for_callbacks()
                    failure = {
                        'status': 'failed',
                        'completed_round': round_number - 1,
                        'failed_round': round_number,
                        'failed_stakeholder': stakeholder_id,
                        'error': str(error),
                        'agents': {
                            agent_id: {
                                'system_instructions': round_agent.system_instructions,
                                'prompt': stakeholder_prompts[agent_id],
                                'raw_response': round_agent.responses[-1] if round_agent.responses else None,
                            }
                            for agent_id, round_agent in agents.items()
                        },
                    }
                    try:
                        on_round_failed(failure)
                    except OSError as save_error:
                        message += f'\nCould not save failure diagnostics: {save_error}\nRaw response:\n{raw_response}'
                else:
                    message += f'\nRaw response:\n{raw_response}'
                raise RuntimeError(message) from error

            round_responses[stakeholder_id] = {
                'system_instructions': agent.system_instructions,
                'consequences': consequences,
            }

        responses = round_responses
        generated = {
            'status': 'incomplete',
            'completed_round': round_number,
            'agents': responses,
        }
        usage_monitor.wait_for_callbacks()
        usage_monitor.print_summary(round_number=round_number)
        if on_round_completed is not None:
            on_round_completed(generated)

    print(f'  ROUNDS COMPLETED')

    scenario = '\n'.join([prompts['scenario_heading'], factors['scenario_name'], factors['scenario']])
    wheel_texts = [
        format_wheel(responses[stakeholder_id]['consequences'])
        for stakeholder_id in factors['stakeholders']
    ]
    return run_moderator(
        moderator_prompts, factors, scenario, wheel_texts,
        model, model_kwargs, usage_monitor, generated, on_round_failed,
    )


def format_wheel(consequences):
    lines = []
    for first in consequences.values():
        lines.append(f"{first['id']} First-order implication: {first['text']}")
        for second in first['next_order'].values():
            second_path = f"{first['id']}.{second['id']}"
            lines.append(f"  {second_path} Second-order implication: {second['text']}")
            for consequence in second['next_order'].values():
                consequence_path = f"{second_path}.{consequence['id']}"
                lines.append(f"    {consequence_path} Systemic consequence: {consequence['systemic-consequence']}")
                lines.append(f"    {consequence_path} Significant impact: {consequence['significant-impact']}")
    
    return '\n'.join(lines)


def run_round(stakeholders, prompts, model, model_kwargs, usage_monitor, round_number):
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
    print(f'    Generating with {len(stakeholders)} stakeholder agents...')
    structure.process()

    return agents


def prepare_stakeholder_prompts(factors, prompts, round_number, previous_responses=None):
    guiding_question = factors.get('guiding_question')
    if not isinstance(guiding_question, str) or not guiding_question.strip():
        raise ValueError(f'Domain {factors["domain"]!r} needs a nonempty guiding_question.')
    
    project_context = prompts['project_context'].format(guiding_question=guiding_question)
    scenario = '\n'.join([prompts['scenario_heading'], factors['scenario_name'], factors['scenario']])
    instructions = ' '.join([project_context, prompts[f'agent_task{round_number}'], prompts[f'agent_format{round_number}']])
    
    stakeholder_prompts = {}
    for stakeholder_id in factors['stakeholders']:
        prompt = f'{instructions}\n\n{scenario}'
        if round_number > 1:
            paths = []
            for first in previous_responses[stakeholder_id]['consequences'].values():
                first_path = {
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

            prompt += f"\n\n{prompts[f'agent_input{round_number}']}\n{json.dumps(paths, ensure_ascii=False)}"

        stakeholder_prompts[stakeholder_id] = prompt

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
            available_ids = [node['id'] for node in first_order.values()]
            raise response_line_error(
                response, line_number,
                f'Expected a supplied integer first-order-id; received {parent_id!r}. '
                f'Available first-order IDs: {available_ids}.',
            )
        source_key = (parent_id, consequence['second-order-id'])
        if source_key in seen_ids:
            raise response_line_error(
                response, line_number,
                f'Repeated second-order-id {consequence["second-order-id"]} under first-order-id {parent_id}.',
            )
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
            available_paths = [
                (first['id'], second['id'])
                for first in second_order.values()
                for second in first['next_order'].values()
            ]
            raise response_line_error(
                response, line_number,
                f'Expected a supplied integer first-order-id and second-order-id pair; '
                f'received {(first_id, second_id)!r}. Available paths: {available_paths}.',
            )

        source_key = (first_id, second_id, consequence['systemic-consequence-id'])
        if source_key in seen_ids:
            raise response_line_error(
                response, line_number,
                f'Repeated systemic-consequence-id {consequence["systemic-consequence-id"]} '
                f'under path {(first_id, second_id)}.',
            )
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


def response_line_error(response, line_number, message):
    raw_line = re.split(r'\r\n|\r|\n', response)[line_number - 1]
    return ValueError(f'Line {line_number}: {message}\nRaw line: {raw_line}')


def decode_response_object(pairs):
    id_fields = {'first-order-id', 'second-order-id', 'systemic-consequence-id'}
    consequence = {}
    for field, value in pairs:
        if field in id_fields and isinstance(value, str):
            digits = value.strip()
            if digits.isascii() and digits.isdecimal():
                value = int(digits)

        if field in consequence:
            if field not in id_fields:
                raise ValueError(f'Repeated field {field!r}.')
            previous = consequence[field]
            if type(previous) is not int or type(value) is not int or previous < 1 or previous != value:
                raise ValueError(f'Conflicting or invalid repeated {field}: {previous!r} and {value!r}.')

        consequence[field] = value

    return consequence


def iter_response_objects(response):
    # Each entry starts on a new line, but the object itself may span several.
    response = response.replace('\r\n', '\n').replace('\r', '\n')
    decoder = json.JSONDecoder(object_pairs_hook=decode_response_object)
    next_token = re.compile(r'[^ \t\n]')
    end = 0
    line_number = 1
    while match := next_token.search(response, end):
        start = match.start()
        line_breaks = response.count('\n', end, start)
        if end and line_breaks == 0:
            raise response_line_error(response, line_number, 'Expected a newline after the JSON object.')
        line_number += line_breaks

        try:
            consequence, end = decoder.raw_decode(response, start)
        except json.JSONDecodeError as error:
            raise response_line_error(
                response, error.lineno, f'Invalid JSON at column {error.colno}: {error.msg}.',
            ) from error
        except ValueError as error:
            raise response_line_error(response, line_number, str(error)) from error

        yield line_number, consequence
        line_number += response.count('\n', start, end)


def parse_jsonl(response, expected_fields, id_field, text_fields, consecutive_ids=True):
    if not isinstance(response, str):
        raise ValueError(f'Expected a JSONL string; received {type(response).__name__}.')

    entries = []
    for line_number, consequence in iter_response_objects(response):
        if not isinstance(consequence, dict):
            raise response_line_error(
                response, line_number, f'Expected a JSON object; received {type(consequence).__name__}.',
            )

        if set(consequence) != expected_fields:
            missing_fields = sorted(expected_fields - set(consequence))
            unexpected_fields = sorted(set(consequence) - expected_fields)
            raise response_line_error(
                response, line_number,
                f'Incorrect fields. Missing fields: {missing_fields}. Unexpected fields: {unexpected_fields}.',
            )

        if type(consequence[id_field]) is not int or consequence[id_field] < 1:
            raise response_line_error(
                response, line_number,
                f'Expected a positive integer {id_field}; received {consequence[id_field]!r} '
                f'({type(consequence[id_field]).__name__}).',
            )
        expected_id = len(entries) + 1
        if consecutive_ids and consequence[id_field] != expected_id:
            raise response_line_error(
                response, line_number,
                f'Expected {id_field} {expected_id}; received {consequence[id_field]!r}.',
            )
        
        for field in text_fields:
            if not isinstance(consequence[field], str) or not consequence[field].strip():
                raise response_line_error(
                    response, line_number,
                    f'Expected a nonempty {field} string; received {consequence[field]!r} '
                    f'({type(consequence[field]).__name__}).',
                )

        entries.append((line_number, consequence))

    if not entries:
        raise ValueError('The response contains no consequences.')

    return entries
