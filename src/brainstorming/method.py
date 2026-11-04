"""Generate systemic consequences with independent stakeholder agents."""

import json
from pathlib import Path

from plurals.agent import Agent
from plurals.deliberation import Ensemble

from scripts.usage_monitor import AgentUsageCallback
from scripts.utils import load_prompts


def run_brainstorming(factors, model, reasoning_effort, temperature, usage_monitor):
    prompts = load_prompts(Path(__file__).with_name('prompts.json'))
    prompt = ' '.join([
        prompts['agent_task'], prompts['agent_format'],
        prompts['agent_input'], factors['scenario'],
    ])
    stakeholders = factors['stakeholders']

    model_kwargs = {'reasoning_effort': reasoning_effort}
    if temperature is not None:
        model_kwargs['temperature'] = temperature

    agents = {}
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

    structure = Ensemble(agents=list(agents.values()))
    usage_monitor.expect_round()
    structure.process()

    return {'prompt': prompt, 'agents': process_responses(agents)}


def process_responses(agents):
    agent_responses = {}
    for stakeholder_id, agent in agents.items():
        if not agent.responses or not agent.responses[-1]:
            raise RuntimeError(f'No response from {stakeholder_id}; run was not saved.')

        try:
            consequences = parse_consequences(agent.responses[-1])
        except ValueError as error:
            raise RuntimeError(
                f'Invalid consequences from {stakeholder_id}; run was not saved. {error}\n'
                f'Raw response:\n{agent.responses[-1]}'
            ) from error

        agent_responses[stakeholder_id] = {
            'system_instructions': agent.system_instructions,
            'consequences': consequences,
        }

    return agent_responses


def parse_consequences(response):
    consequences = []
    expected_fields = {'systemic-consequence-id', 'systemic-consequence', 'significant-impact'}

    for line_number, line in enumerate(response.splitlines(), start=1):
        if not line.strip():
            continue

        try:
            consequence = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f'Line {line_number} is not valid JSON: {error.msg}.') from error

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
