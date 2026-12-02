import json
from pathlib import Path

from plurals.agent import Agent
from plurals.deliberation import Ensemble

from moderator import load_moderator_prompts, run_moderator
from scripts.usage_monitor import AgentUsageCallback
from scripts.utils import decode_response_object, load_prompts


def run_listing(factors, model, reasoning_effort, temperature, usage_monitor, on_failed=None):
    guiding_question = factors.get('guiding_question')
    if not isinstance(guiding_question, str) or not guiding_question.strip():
        raise ValueError(f'Domain {factors["domain"]!r} needs a nonempty guiding_question.')
    
    prompts = load_prompts(Path(__file__).with_name('prompts.json'))
    moderator_prompts = load_moderator_prompts('listing')
    agent_task = prompts['agent_task'].format(guiding_question=guiding_question)
    scenario = '\n'.join([prompts['agent_input'], factors['scenario_name'], factors['scenario']])
    prompt = f"{agent_task} {prompts['agent_format']}\n\n{scenario}"

    model_kwargs = {'reasoning_effort': reasoning_effort}
    if temperature is not None:
        model_kwargs['temperature'] = temperature

    agents = {}
    stakeholders = factors['stakeholders']
    for stakeholder_id, stakeholder in stakeholders.items():
        callback = AgentUsageCallback(usage_monitor, stakeholder_id)
        agent_kwargs = {
            **model_kwargs,
            'success_callback': [callback],
            'failure_callback': [callback],
        }
        agents[stakeholder_id] = Agent(
            persona=stakeholder['description'],
            persona_template='default',
            task=prompt,
            model=model,
            kwargs=agent_kwargs,
        )

    structure = Ensemble(agents=list(agents.values()), shuffle=False)
    usage_monitor.expect_round()
    print(f'    Generating with {len(stakeholders)} stakeholder agents...')
    structure.process()
    responses = process_responses(agents, usage_monitor, on_failed)

    return run_moderator(
        moderator_prompts, factors, scenario, structure.responses,
        model, model_kwargs, usage_monitor, {'agents': responses}, on_failed,
    )


def process_responses(agents, usage_monitor, on_failed=None):
    agent_responses = {}
    for stakeholder_id, agent in agents.items():
        raw_response = agent.responses[-1] if agent.responses else None

        try:
            consequences = parse_consequences(raw_response)
        except ValueError as error:
            message = f'Invalid consequences from {stakeholder_id}; run was not accepted.\n{error}'
            if on_failed is not None:
                usage_monitor.wait_for_callbacks()
                failure = {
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

        agent_responses[stakeholder_id] = {
            'system_instructions': agent.system_instructions,
            'consequences': consequences,
        }

    return agent_responses


def parse_consequences(response):
    if not isinstance(response, str) or not response.strip():
        raise ValueError('Expected a nonempty JSONL response with consequences.')

    consequences = []
    expected_fields = {'systemic-consequence-id', 'systemic-consequence', 'significant-impact'}

    for line_number, line in enumerate(response.splitlines(), start=1):
        if not line.strip():
            continue

        try:
            consequence = json.loads(line, object_pairs_hook=decode_response_object)
        except json.JSONDecodeError as error:
            raise ValueError(f'Line {line_number} is not valid JSON: {error.msg}.') from error
        except ValueError as error:
            raise ValueError(f'Line {line_number}: {error}') from error

        if not isinstance(consequence, dict):
            raise ValueError(
                f'Line {line_number} must be a JSON object, got {type(consequence).__name__}. '
                f'Received entry: {line.strip()}'
            )
        if set(consequence) != expected_fields:
            missing_fields = sorted(expected_fields - consequence.keys())
            unexpected_fields = sorted(consequence.keys() - expected_fields)
            raise ValueError(
                f'Line {line_number} has incorrect fields. '
                f'Missing: {missing_fields}; unexpected: {unexpected_fields}. '
                f'Received entry: {line.strip()}'
            )
        if type(consequence['systemic-consequence-id']) is not int or consequence['systemic-consequence-id'] != len(consequences) + 1:
            raise ValueError(f'Line {line_number} must have integer systemic-consequence-id {len(consequences) + 1}.')

        for field in ('systemic-consequence', 'significant-impact'):
            if not isinstance(consequence[field], str) or not consequence[field].strip():
                raise ValueError(f'Line {line_number} must have a nonempty {field} string.')

        consequences.append(consequence)

    if not consequences:
        raise ValueError('The response contains no consequences.')

    return consequences
