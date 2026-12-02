import json
from pathlib import Path
from string import Template

from plurals.deliberation import Moderator
from plurals.helpers import format_previous_responses

from scripts.usage_monitor import AgentUsageCallback
from scripts.utils import decode_response_object, load_prompts


def load_moderator_prompts(method):
    prompts = load_prompts(Path(__file__).with_name('prompts.json'))
    instructions = Template(prompts[f'{method}_combination_instructions'])
    return {
        'persona': prompts['persona'],
        'task': prompts['task'].replace('{method_description}', prompts[f'{method}_description']),
        # Plurals fills in ${previous_responses} when the moderator runs.
        'combination_instructions': instructions.safe_substitute(
            general_recap=prompts['general_recap'], output_format=prompts['output_format'],
        ),
    }


def run_moderator(prompts, factors, scenario, responses, model, model_kwargs, usage_monitor, generated, on_failed=None):
    stakeholders = factors['stakeholders']
    raw_recap = None
    
    try:
        labels = [stakeholder['name'] for stakeholder in stakeholders.values()]
        labeled_responses = format_previous_responses(responses, agent_names=labels)

        callback = AgentUsageCallback(usage_monitor, 'moderator')
        moderator = Moderator(
            persona=prompts['persona'],
            task=prompts['task'].format(guiding_question=factors['guiding_question'], scenario=scenario),
            combination_instructions=prompts['combination_instructions'],
            model=model,
            kwargs={**model_kwargs, 'success_callback': [callback], 'failure_callback': [callback]},
        )
        
        usage_monitor.expect_request('moderator')
        print('    Moderator is summarizing the stakeholder responses...')
        raw_recap = moderator.process(previous_responses=labeled_responses)
        recap = parse_moderator_recap(raw_recap, stakeholders)
    except Exception as error:
        if on_failed is not None:
            usage_monitor.wait_for_callbacks()
            on_failed({
                **generated,
                'status': 'failed',
                'moderator': {'error': str(error), 'raw_response': raw_recap},
            })
        raise RuntimeError(f'Moderator failed: {error}') from error

    return {**generated, 'status': 'complete', 'moderator': recap}


def parse_moderator_recap(response, stakeholders):
    if not isinstance(response, str) or not response.strip():
        raise ValueError('Expected a nonempty moderator response.')

    recap = json.loads(response, object_pairs_hook=decode_response_object)
    if not isinstance(recap, dict) or recap.keys() != {'stakeholder_recaps', 'general_recap'}:
        raise ValueError('Expected stakeholder_recaps and general_recap in the moderator response.')
    general_recap = recap['general_recap']
    if not isinstance(general_recap, str) or not general_recap.strip():
        raise ValueError('Expected a nonempty general recap.')

    by_label = recap['stakeholder_recaps']
    if not isinstance(by_label, dict) or len(by_label) != len(stakeholders):
        raise ValueError('Expected one recap per stakeholder.')
    by_stakeholder = {}
    for stakeholder_id, stakeholder in stakeholders.items():
        label = stakeholder['name']
        summary = by_label.get(label)
        if not isinstance(summary, str) or not summary.strip():
            raise ValueError(f'Expected a nonempty recap for {label!r}.')
        by_stakeholder[stakeholder_id] = {'role': label, 'recap': summary.strip()}

    return {'stakeholder_recaps': by_stakeholder, 'general_recap': general_recap.strip()}
