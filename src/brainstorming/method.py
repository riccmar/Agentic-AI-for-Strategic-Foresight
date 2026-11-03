"""Generate systemic risks with independent stakeholder agents."""

import json
from pathlib import Path

from plurals.agent import Agent
from plurals.deliberation import Ensemble

from scripts.usage_monitor import AgentUsageCallback
from scripts.utils import load_prompts


def run_brainstorming(factors, model, temperature, usage_monitor):
    prompts = load_prompts(Path(__file__).with_name('prompts.json'))
    prompt = ' '.join([
        prompts['agent_task'], prompts['agent_format'],
        prompts['agent_input'], factors['scenario'],
    ])
    stakeholders = factors['stakeholders']

    model_kwargs = {'temperature': float(temperature)}
    if model == 'gpt-6-luna':
        # Luna accepts temperature when additional reasoning is disabled.
        model_kwargs['reasoning_effort'] = 'none'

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
    structure.process()

    return {'prompt': prompt, 'agents': process_responses(agents)}


def process_responses(agents):
    agent_responses = {}
    for stakeholder_id, agent in agents.items():
        if not agent.responses or not agent.responses[-1]:
            raise RuntimeError(f'No response from {stakeholder_id}; run was not saved.')

        try:
            risks = parse_risks(agent.responses[-1])
        except ValueError as error:
            raise RuntimeError(f'Invalid risks from {stakeholder_id}; run was not saved. {error}') from error

        agent_responses[stakeholder_id] = {
            'system_instructions': agent.system_instructions,
            'risks': risks,
        }

    return agent_responses


def parse_risks(response):
    risks = []
    expected_fields = {'risk-id', 'systemic-risk', 'significant-impact'}

    for line_number, line in enumerate(response.splitlines(), start=1):
        if not line.strip():
            continue

        try:
            risk = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f'Line {line_number} is not valid JSON: {error.msg}.') from error

        if not isinstance(risk, dict) or set(risk) != expected_fields:
            raise ValueError(f'Line {line_number} must contain only risk-id, systemic-risk, and significant-impact.')
        if type(risk['risk-id']) is not int or risk['risk-id'] != len(risks) + 1:
            raise ValueError(f'Line {line_number} must have integer risk-id {len(risks) + 1}.')
        
        for field in ('systemic-risk', 'significant-impact'):
            if not isinstance(risk[field], str) or not risk[field].strip():
                raise ValueError(f'Line {line_number} must have a nonempty {field} string.')

        risks.append(risk)

    if not risks:
        raise ValueError('The response contains no risks.')

    return risks
