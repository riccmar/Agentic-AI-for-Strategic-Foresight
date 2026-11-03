import json
from pathlib import Path

from brainstorming.method import run_brainstorming
from scripts.usage_monitor import UsageMonitor
from scripts.utils import load_factors


PROJECT_DIR = Path(__file__).resolve().parents[2]
RUNS_DIR = PROJECT_DIR / 'data/runs/generation'
METHODS = ('brainstorming', 'futures_wheel')


def get_runs_dir(method):
    return RUNS_DIR / method


def save_responses(result, savename):
    runs_dir = get_runs_dir(result['method'])
    runs_dir.mkdir(parents=True, exist_ok=True)
    output_path = runs_dir / f'{savename}.json'

    # Publish the final file after the full result has been written successfully.
    temporary_path = output_path.with_suffix('.json.tmp')
    temporary_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    temporary_path.replace(output_path)

    print(f'Saved {output_path}')


def run_generation(taskname, scenario, stakeholder_set, model, temperature, savename, method):
    if method == 'futures_wheel':
        raise NotImplementedError('The three-layer Futures Wheel is not implemented yet.')

    factors = load_factors(scenario, stakeholder_set)
    print(f"Running {method} with {len(factors['stakeholders'])} stakeholder agents")

    usage_monitor = UsageMonitor('generation', taskname, savename, model, factors['stakeholders'])
    usage_monitor.context['method'] = method
    try:
        generated = run_brainstorming(factors, model, temperature, usage_monitor)
    finally:
        usage_monitor.wait_for_callbacks()
        usage_monitor.print_summary()

    for stakeholder_id, response in generated['agents'].items():
        response['usage'] = usage_monitor.summary(stakeholder_id)

    result = {
        'task': taskname,
        'method': method,
        'scenario': factors['scenario'],
        'stakeholder_set': stakeholder_set,
        'structure': 'Ensemble',
        'model': {
            'name': model,
            'temperature': temperature,
        },
        **generated,
        'usage': usage_monitor.summary(),
    }
    if model == 'gpt-6-luna':
        result['model']['reasoning_effort'] = 'none'

    save_responses(result, savename)
    return result
