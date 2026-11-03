import json
from pathlib import Path

from plurals.agent import Agent
from plurals.deliberation import Ensemble

from usage_monitor import AgentUsageCallback, UsageMonitor
from utils import load_factors, load_prompts, parse_risks


SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPTS_DIR.parent.parent
RUNS_DIR = PROJECT_DIR / 'data/runs/generation'


def run_brainstorming(prompt, stakeholders, model, temperature, usage_monitor):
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

    return agents


def process_responses(agents, factors, usage_monitor):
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
            'usage': usage_monitor.summary(stakeholder_id),
        }

    return agent_responses


def save_responses(result, savename):
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = RUNS_DIR / f'{savename}.json'

    # Publish the final file after the full result has been written successfully.
    temporary_path = output_path.with_suffix('.json.tmp')
    temporary_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary_path.replace(output_path)
    
    print(f'Saved {output_path}')


def run_generation(taskname, scenario, stakeholder_set, model, temperature, savename):
    # Initialize factors and prompts
    factors = load_factors(scenario, stakeholder_set)
    prompts = load_prompts('generation_prompts.json')
    prompt = ' '.join([
        prompts['agent_task'], prompts['agent_format'],
        prompts['agent_input'], factors['scenario'],
    ])

    # Run one independent brainstorming round and collect each stakeholder's output.
    print(f"Running {savename} with {len(factors['stakeholders'])} stakeholder agents")
    usage_monitor = UsageMonitor('generation', taskname, savename, model, factors['stakeholders'])
    try:
        agents = run_brainstorming(prompt, factors['stakeholders'], model, temperature, usage_monitor)
    finally:
        usage_monitor.wait_for_callbacks()
        usage_monitor.print_summary()
    
    agent_responses = process_responses(agents, factors, usage_monitor)

    result = {
        'task': taskname,
        'scenario': factors['scenario'],
        'stakeholder_set': stakeholder_set,
        'structure': 'Ensemble',
        'model': {
            'name': model,
            'temperature': temperature,
        },
        'prompt': prompt,
        'agents': agent_responses,
        'usage': usage_monitor.summary(),
    }
    if model == 'gpt-6-luna':
        result['model']['reasoning_effort'] = 'none'

    save_responses(result, savename)
    
    return result
